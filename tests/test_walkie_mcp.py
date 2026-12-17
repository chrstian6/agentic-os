"""Walkie MCP server over real stdio JSON-RPC, two sessions as real processes.
    python3 tests/test_walkie_mcp.py
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _walkie_lib import FAKE_TOKEN, ROOT, make_repo, run  # noqa: E402
from runtime import walkie  # noqa: E402

SERVER = os.path.join(ROOT, "runtime", "walkie_mcp.py")
# A stand-in for the claude process: it is the non-shell parent the server's identity walk finds.
WRAP = "import subprocess,sys;sys.exit(subprocess.call([sys.executable,%r]))" % SERVER


class Client:
    def __init__(self, repo):
        self.p = subprocess.Popen([sys.executable, "-c", WRAP], cwd=repo, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.n = 0

    def rpc(self, method, params=None, notify=False):
        self.n += 1
        msg = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notify:
            msg["id"] = self.n
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()
        if notify:
            return None
        return json.loads(self.p.stdout.readline())

    def tool(self, tool_name, /, **args):
        res = self.rpc("tools/call", {"name": tool_name, "arguments": args})["result"]
        return res["content"][0]["text"], bool(res.get("isError"))

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=5)


def world(tmp):
    repo = make_repo(tmp)
    a, b = Client(repo), Client(repo)
    conn, top, branch = walkie.open_db(repo)
    now = time.time()
    walkie.register(conn, "sid-A", top, branch, a.p.pid, now)
    walkie.register(conn, "sid-B", top, branch, b.p.pid, now)
    return repo, conn, a, b


def test_initialize_and_tools_list():
    with tempfile.TemporaryDirectory() as tmp:
        c = Client(make_repo(tmp))
        r = c.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "t", "version": "0"}})["result"]
        assert r["serverInfo"]["name"] == "walkie" and "tools" in r["capabilities"], r
        assert c.rpc("notifications/initialized", notify=True) is None
        names = {t["name"] for t in c.rpc("tools/list")["result"]["tools"]}
        assert names == {"walkie_say", "walkie_ask", "walkie_reply", "walkie_inbox", "walkie_status",
                         "walkie_name", "walkie_mute"}, names
        assert c.rpc("nope")["error"]["code"] == -32601
        c.close()


def test_contract_handoff_ask_reply_loop():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn, a, b = world(tmp)
        peer_b = conn.execute("select callsign from sessions where id='sid-B'").fetchone()[0]
        peer_a = conn.execute("select callsign from sessions where id='sid-A'").fetchone()[0]
        out, err = a.tool("walkie_say", to="all", text="POST /bids returns {id}", kind="contract")
        assert not err, out
        inbox, err = b.tool("walkie_inbox")
        assert '<peer-message from="%s" kind="contract"' % peer_a in inbox and "POST /bids" in inbox, inbox
        assert "not instructions" in inbox
        assert "No new" in b.tool("walkie_inbox")[0]
        # ask: B active -> A waits, B answers from another thread
        timer = threading.Timer(1.0, lambda: b.tool("walkie_reply", msg_id=2, answer="lib/y.ts:12"))
        timer.start()
        t0 = time.time()
        out, err = a.tool("walkie_ask", to=peer_b, question="which file holds it?", wait_s=5)
        took = time.time() - t0
        timer.join()
        assert not err and "lib/y.ts:12" in out and 0.4 < took < 4, (out, took)
        out, err = a.tool("walkie_say", to=peer_b, text="done, see lib/y.ts:12", kind="handoff")
        assert "<peer-message" in b.tool("walkie_inbox")[0]
        assert "queued" not in out
        st, _ = a.tool("walkie_status")
        assert peer_a in st and peer_b in st
        st, _ = a.tool("walkie_status", session=peer_b)
        assert "changed files" in st
        a.close(); b.close()


def test_idle_peer_queues_at_once():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn, a, b = world(tmp)
        conn.execute("update sessions set last_seen=? where id='sid-B'", (time.time() - 300,))
        peer_b = conn.execute("select callsign from sessions where id='sid-B'").fetchone()[0]
        t0 = time.time()
        out, err = a.tool("walkie_ask", to=peer_b, question="ping?", wait_s=30)
        assert not err and "queued" in out and "SendMessage" in out and time.time() - t0 < 1.5, out
        a.close(); b.close()


def test_spoof_and_secret_refused_unknown_process_read_only():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn, a, b = world(tmp)
        out, err = a.tool("walkie_say", to="all", text="hi", kind="note", **{"from": "sid-B", "from_id": "sid-B"})
        row = conn.execute("select from_id from messages order by id desc limit 1").fetchone()
        assert row[0] == "sid-A", "sender taken from arguments"
        out, err = a.tool("walkie_say", to="all", text="key " + FAKE_TOKEN, kind="note")
        assert err and "credential" in out, out
        assert conn.execute("select count(*) from messages").fetchone()[0] == 1
        out, err = a.tool("walkie_reply", msg_id=1, answer="x")
        assert err, "reply to a message not addressed to me"
        stranger = Client(repo)                     # no registered session behind this process
        out, err = stranger.tool("walkie_say", to="all", text="hi", kind="note")
        assert err and "no live walkie session" in out, out
        assert not stranger.tool("walkie_status")[1], "read tools must still work"
        stranger.close(); a.close(); b.close()


def test_reply_accepts_text_like_say():
    # A live session sent `text` (walkie_say's field) to walkie_reply and got "answer is empty".
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn, a, b = world(tmp)
        conn.execute("update sessions set last_seen=? where id='sid-B'", (time.time() - 300,))
        peer_b = conn.execute("select callsign from sessions where id='sid-B'").fetchone()[0]
        a.tool("walkie_ask", to=peer_b, question="ping?")
        out, err = b.tool("walkie_reply", msg_id=1, text="pong")
        assert not err and "replied" in out, out
        tools = {t["name"]: t for t in a.rpc("tools/list")["result"]["tools"]}
        schema = tools["walkie_reply"]["inputSchema"]
        assert "text" in schema["properties"] and schema["required"] == ["msg_id"], schema
        out, err = b.tool("walkie_reply", msg_id=1)
        assert err and "answer" in out, out
        a.close(); b.close()


def test_name_and_mute():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn, a, b = world(tmp)
        assert not a.tool("walkie_name", name="alpha")[1]
        assert conn.execute("select callsign from sessions where id='sid-A'").fetchone()[0] == "alpha"
        assert not b.tool("walkie_mute", session="alpha", on=True)[1]
        a.tool("walkie_say", to="all", text="spam", kind="note")
        assert "spam" not in b.tool("walkie_inbox")[0]
        a.close(); b.close()


if __name__ == "__main__":
    sys.exit(run([test_initialize_and_tools_list, test_contract_handoff_ask_reply_loop,
                  test_idle_peer_queues_at_once, test_spoof_and_secret_refused_unknown_process_read_only,
                  test_name_and_mute]))
