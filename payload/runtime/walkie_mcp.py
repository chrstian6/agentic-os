#!/usr/bin/env python3
"""Walkie MCP server: JSON-RPC 2.0 over stdio, newline-delimited, standard library only.

Who is calling is never an argument: the server walks up its own parent chain to the Claude
process and asks the walkie DB which one live session that process runs (walkie.identify).
Tools that write refuse when zero or several sessions match; read tools still answer.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from runtime import walkie  # noqa: E402

PROTOCOL = "2025-06-18"
POLL_S = 0.5


def _schema(props, required):
    return {"type": "object", "properties": props, "required": required}


_S = {"type": "string"}
TOOLS = [
    ("walkie_say", "Tell a peer session (callsign, session id or 'all') something short, citing "
     "file:line. kind: note, intent (what you are about to edit), contract (an interface other "
     "sessions rely on; pin_key replaces an earlier pin), handoff (your work is done).",
     _schema({"to": _S, "text": _S, "kind": {"type": "string", "enum": list(walkie.SAY_KINDS)},
              "file_hint": _S, "pin_key": _S}, ["to", "text", "kind"])),
    ("walkie_ask", "Ask one peer a short question. An active peer is awaited up to wait_s (max 30); "
     "an idle one is queued and you continue.",
     _schema({"to": _S, "question": _S, "file_hint": _S, "wait_s": {"type": "number"}},
             ["to", "question"])),
    ("walkie_reply", "Answer an ask addressed to you (msg_id from the peer-message). Put the answer "
     "in `answer` (`text` also works).",
     _schema({"msg_id": {"type": "integer"}, "answer": _S, "text": _S,
              "files": {"type": "array", "items": _S}}, ["msg_id"])),
    ("walkie_inbox", "Messages and events not yet delivered to you; marks them delivered.",
     _schema({}, [])),
    ("walkie_status", "Roster, or one session's branch, changed files, intent and pinned contracts.",
     _schema({"session": _S}, [])),
    ("walkie_name", "Set your callsign.", _schema({"name": _S}, ["name"])),
    ("walkie_mute", "Stop (or resume) delivery of one sender to you.",
     _schema({"session": _S, "on": {"type": "boolean"}}, ["session", "on"])),
]


class Ctx:
    def __init__(self):
        start = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
        self.cwd = start
        self.pid = walkie.find_claude_pid()

    def db(self):
        opened = walkie.open_db(self.cwd)
        if not opened:
            raise walkie.WalkieError("not inside a git repository")
        return opened[0]

    def me(self, conn):
        return walkie.identify(conn, self.pid, time.time())["id"]


def call(ctx, tool, a):
    conn, now = ctx.db(), time.time()
    if tool == "walkie_inbox":
        me = ctx.me(conn)
        walkie.touch(conn, me, now)
        return walkie.deliver(conn, me, now, cap=10 ** 6) or "No new messages."
    if tool == "walkie_status":
        try:
            me = ctx.me(conn)
        except walkie.WalkieError:
            me = None
        return walkie.describe(conn, a.get("session"), me, now)
    me = ctx.me(conn)               # every remaining tool writes: identity is required
    walkie.touch(conn, me, now)
    if tool == "walkie_say":
        mid = walkie.say(conn, me, a.get("to"), a.get("kind"), a.get("text"), now,
                         a.get("file_hint"), a.get("pin_key"))
        return "sent (msg_id=%d)" % mid
    if tool == "walkie_reply":
        # walkie_say names its field `text`; peers carry that name over, so take it here too.
        answer = a.get("answer") or a.get("text")
        return "replied (msg_id=%d)" % walkie.reply(conn, me, a.get("msg_id"), answer, now,
                                                    a.get("files"))
    if tool == "walkie_name":
        return "callsign is now %s" % walkie.name(conn, me, a.get("name"), now)
    if tool == "walkie_mute":
        who = walkie.mute(conn, me, a.get("session"), bool(a.get("on")), now)
        return "%s %s" % ("muted" if a.get("on") else "unmuted", who)
    if tool == "walkie_ask":
        return _ask(conn, me, a)
    raise walkie.WalkieError("unknown tool %s" % tool)


def _ask(conn, me, a):
    now = time.time()
    mid, status = walkie.ask(conn, me, a.get("to"), a.get("question"), now, a.get("file_hint"))
    if status != "active":
        return ("msg_id=%d queued (peer is %s). Continue with other work, or use SendMessage if "
                "urgent." % (mid, status))
    cap = min(float(a.get("wait_s") or 0), walkie.cfg()["ask_max_wait_s"])
    deadline = time.time() + cap
    while time.time() < deadline:
        time.sleep(POLL_S)
        hit = walkie.reply_for(conn, me, mid, time.time())
        if hit:
            return "msg_id=%d answered:\n%s" % (mid, walkie.render([hit]))
    return "msg_id=%d sent; the peer is active but has not answered yet. It will see it at the end of its turn." % mid


def _err(mid, code, message):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def handle(ctx, msg):
    if not isinstance(msg, dict):
        return _err(None, -32600, "invalid request: a JSON-RPC message is an object")
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:                       # a notification: no reply
        return None
    if isinstance(mid, (dict, list, bool)) or not isinstance(method, str):
        return _err(None, -32600, "invalid request")
    if not isinstance(msg.get("params", {}), dict) and msg.get("params") is not None:
        return _err(mid, -32602, "params must be an object")
    ok = lambda result: {"jsonrpc": "2.0", "id": mid, "result": result}      # noqa: E731
    if method == "initialize":
        return ok({"protocolVersion": (msg.get("params") or {}).get("protocolVersion") or PROTOCOL,
                   "capabilities": {"tools": {}}, "serverInfo": {"name": "walkie", "version": "1"}})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": [{"name": n, "description": d, "inputSchema": s} for n, d, s in TOOLS]})
    if method == "tools/call":
        p = msg.get("params") or {}
        args = p.get("arguments") or {}
        if p.get("name") not in [t[0] for t in TOOLS]:
            return _err(mid, -32602, "unknown tool")
        if not isinstance(args, dict):
            return _err(mid, -32602, "arguments must be an object")
        try:
            text, err = call(ctx, p["name"], args), False
        except walkie.WalkieError as exc:
            text, err = str(exc), True
        except Exception as exc:          # a bug must not kill the server
            text, err = "walkie error: %s: %s" % (type(exc).__name__, exc), True
        return ok({"content": [{"type": "text", "text": text}], "isError": err})
    return _err(mid, -32601, "method not found")


def main():
    ctx = Ctx()
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            out = handle(ctx, json.loads(line))
        except ValueError:
            out = _err(None, -32700, "parse error")
        except Exception as exc:          # one bad line must never end the server
            out = _err(None, -32603, "internal error: %s" % type(exc).__name__)
        if out is not None:
            sys.stdout.write(json.dumps(out) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
