"""Walkie store: presence, messages, expiry, identity.
    python3 tests/test_walkie_store.py
"""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _walkie_lib import FAKE_TOKEN, ROOT, make_repo, run  # noqa: E402
from runtime import walkie  # noqa: E402

T = 10_000.0


def pair(tmp):
    repo = make_repo(tmp)
    conn, top, branch = walkie.open_db(repo)
    a = walkie.register(conn, "sid-A", top, branch, 111, now=T)
    b = walkie.register(conn, "sid-B", top, branch, 222, now=T + 1)
    return conn, a, b


def kinds(items):
    return [i["kind"] for i in items]


# ---- 1. presence -------------------------------------------------------------------------

def test_presence_hello_roster_bye_status():
    with tempfile.TemporaryDirectory() as tmp:
        conn, a, b = pair(tmp)
        assert a["callsign"] != b["callsign"]
        names = {s["callsign"] for s in walkie.roster(conn, T + 2)}
        assert names == {a["callsign"], b["callsign"]}
        assert "hello" in kinds(walkie.collect(conn, "sid-A", T + 2)), "A never saw B's hello"
        assert a["callsign"] in walkie.roster_text(conn, "sid-B", T + 2)
        assert walkie.status_of(T, T + 30) == "active"
        assert walkie.status_of(T, T + 120) == "idle"
        assert walkie.status_of(T, T + 31 * 60) == "away"
        assert [s["callsign"] for s in walkie.roster(conn, T + 31 * 60)] == []
        walkie.touch(conn, "sid-A", T + 40 * 60)
        walkie.end(conn, "sid-B", T + 40 * 60)
        items = walkie.collect(conn, "sid-A", T + 40 * 60)
        assert "bye" in kinds(items), items
        assert {s["callsign"] for s in walkie.roster(conn, T + 40 * 60)} == {a["callsign"]}


def test_end_releases_in_one_transaction():
    with tempfile.TemporaryDirectory() as tmp:
        conn, a, b = pair(tmp)
        walkie.say(conn, "sid-B", "all", "intent", "editing lib/x.ts", T + 5, file_hint="lib/x.ts")
        conn.execute("insert into claims values('sid-B','/c','f','br',?)", (T,))
        conn.execute("insert into locks values('migration','0400','sid-B',?)", (T + 999,))
        walkie.end(conn, "sid-B", T + 10)
        assert conn.execute("select count(*) from claims").fetchone()[0] == 0
        assert conn.execute("select count(*) from locks").fetchone()[0] == 0
        assert walkie.collect(conn, "sid-A", T + 11, kinds_only=("intent",)) == []


def test_new_session_same_pid_supersedes():
    with tempfile.TemporaryDirectory() as tmp:
        conn, a, b = pair(tmp)
        walkie.register(conn, "sid-A2", a["checkout"], "br", 111, now=T + 5)
        assert walkie.identify(conn, 111, T + 6)["id"] == "sid-A2"


# ---- 3. messages ---------------------------------------------------------------------------

def test_inbox_order_and_read_once():
    with tempfile.TemporaryDirectory() as tmp:
        conn, a, b = pair(tmp)
        walkie.say(conn, "sid-B", "all", "note", "n", T + 2)
        walkie.say(conn, "sid-B", "all", "contract", "c", T + 4, pin_key="k1")
        walkie.say(conn, "sid-B", a["callsign"], "handoff", "h", T + 5)
        walkie.say(conn, "sid-B", "all", "intent", "i", T + 5.5)
        walkie.ask(conn, "sid-B", a["callsign"], "q?", T + 6)
        got = walkie.collect(conn, "sid-A", T + 7)
        assert kinds(got) == ["ask", "handoff", "contract", "intent", "note", "hello"], kinds(got)
        walkie.mark(conn, "sid-A", got, T + 7)
        assert walkie.collect(conn, "sid-A", T + 8) == []
        # a direct message is not seen by a third session
        c = walkie.register(conn, "sid-C", a["checkout"], "br", 333, now=T + 9)
        walkie.say(conn, "sid-B", a["callsign"], "note", "private", T + 10)
        assert walkie.collect(conn, "sid-C", T + 11) == []


def test_text_caps_and_secrets_refused():
    with tempfile.TemporaryDirectory() as tmp:
        conn, a, b = pair(tmp)
        walkie.say(conn, "sid-B", "all", "note", "x" * 300, T + 2)
        for bad in ("x" * 301, "key " + FAKE_TOKEN, "   "):
            try:
                walkie.say(conn, "sid-B", "all", "note", bad, T + 3)
            except walkie.WalkieError:
                continue
            raise AssertionError("accepted %r" % bad[:20])
        assert conn.execute("select count(*) from messages").fetchone()[0] == 1
        try:
            walkie.say(conn, "sid-B", "all", "reply", "t", T + 3)
        except walkie.WalkieError:
            pass
        else:
            raise AssertionError("say accepted kind reply")


def test_expiry_rules():
    with tempfile.TemporaryDirectory() as tmp:
        conn, a, b = pair(tmp)
        walkie.say(conn, "sid-B", "all", "intent", "i1", T + 2)
        walkie.ask(conn, "sid-B", a["callsign"], "q?", T + 2)
        walkie.say(conn, "sid-B", "all", "contract", "c1", T + 2, pin_key="api")
        live = lambda t: sorted(kinds(walkie.collect(conn, "sid-A", t, kinds_only=("ask", "intent", "contract"))))
        assert live(T + 14 * 60) == ["ask", "contract", "intent"]
        assert live(T + 16 * 60) == ["contract", "intent"], "ask must expire at 15 min"
        assert live(T + 2 * 3600 + 5) == ["contract"], "intent 2 h"
        assert live(T + 24 * 3600 + 5) == [], "contract pin 24 h"


def test_intent_ends_on_handoff_and_contract_replaced_by_key():
    with tempfile.TemporaryDirectory() as tmp:
        conn, a, b = pair(tmp)
        walkie.say(conn, "sid-B", "all", "intent", "doing x", T + 2)
        walkie.say(conn, "sid-B", "all", "contract", "v1", T + 3, pin_key="api")
        walkie.say(conn, "sid-B", "all", "contract", "v2", T + 4, pin_key="api")
        walkie.say(conn, "sid-B", "all", "contract", "other", T + 4, pin_key="db")
        assert sorted(c["text"] for c in walkie.pinned(conn, T + 5)) == ["other", "v2"]
        walkie.say(conn, "sid-B", "all", "handoff", "done", T + 6)
        assert walkie.collect(conn, "sid-A", T + 7, kinds_only=("intent",)) == []


def test_ask_reply_loop_and_spoof():
    with tempfile.TemporaryDirectory() as tmp:
        conn, a, b = pair(tmp)
        c = walkie.register(conn, "sid-C", a["checkout"], "br", 333, now=T + 2)
        mid, status = walkie.ask(conn, "sid-B", a["callsign"], "which file?", T + 3, file_hint="lib/x.ts")
        assert status == "active"
        for who in ("sid-B", "sid-C"):
            try:
                walkie.reply(conn, who, mid, "nope", T + 4)
            except walkie.WalkieError:
                continue
            raise AssertionError("%s was allowed to reply" % who)
        walkie.reply(conn, "sid-A", mid, "lib/y.ts:12", T + 5)
        got = walkie.collect(conn, "sid-B", T + 6, kinds_only=("reply",))
        assert [g["text"] for g in got] == ["lib/y.ts:12"]
        try:
            walkie.reply(conn, "sid-A", mid, "x" * 301, T + 5)
        except walkie.WalkieError:
            pass
        else:
            raise AssertionError("long reply accepted")
        for bad_to in ("nobody", "sid-ZZZ"):
            try:
                walkie.say(conn, "sid-B", bad_to, "note", "hi", T + 6)
            except walkie.WalkieError:
                continue
            raise AssertionError("unknown recipient accepted")


def test_mute_hides_sender():
    with tempfile.TemporaryDirectory() as tmp:
        conn, a, b = pair(tmp)
        walkie.mute(conn, "sid-A", b["callsign"], True, T + 2)
        walkie.say(conn, "sid-B", "all", "note", "spam", T + 3)
        assert walkie.collect(conn, "sid-A", T + 4, kinds_only=("note",)) == []
        walkie.mute(conn, "sid-A", b["callsign"], False, T + 5)
        assert len(walkie.collect(conn, "sid-A", T + 6, kinds_only=("note",))) == 1


# ---- 4. identity ---------------------------------------------------------------------------

def _lookup(table):
    return lambda pid: table.get(pid)


def test_parent_chain_skips_shells_max_five():
    t = {100: (50, "python3"), 50: (20, "/bin/sh"), 20: (10, "-zsh"), 10: (1, "claude")}
    assert walkie.find_claude_pid(100, _lookup(t)) == 10
    shells = {100: (91, "python3")}
    for i, pid in enumerate((91, 92, 93, 94, 95)):
        shells[pid] = (pid + 1, "bash")
    shells[96] = (1, "claude")
    assert walkie.find_claude_pid(100, _lookup(shells)) is None, "sixth level must not be reached"
    shells[95] = (96, "claude")
    assert walkie.find_claude_pid(100, _lookup(shells)) == 95


def test_real_process_chain():
    code = "from runtime import walkie; print(walkie.find_claude_pid())"
    r = subprocess.run(["sh", "-c", "%s -c '%s'; true" % (sys.executable, code)], cwd=ROOT,
                       capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=ROOT))
    assert r.stdout.strip() == str(os.getpid()), (r.stdout, r.stderr)


def test_identify_exactly_one():
    with tempfile.TemporaryDirectory() as tmp:
        conn, a, b = pair(tmp)
        assert walkie.identify(conn, 111, T + 2)["id"] == "sid-A"
        for pid in (999,):
            try:
                walkie.identify(conn, pid, T + 2)
            except walkie.WalkieError as exc:
                assert "no live walkie session" in str(exc)
            else:
                raise AssertionError("zero matches accepted")
        conn.execute("update sessions set claude_pid=111 where id='sid-B'")
        try:
            walkie.identify(conn, 111, T + 2)
        except walkie.WalkieError as exc:
            assert "several" in str(exc)
        else:
            raise AssertionError("two matches accepted")
        try:
            walkie.identify(conn, None, T + 2)
        except walkie.WalkieError:
            pass
        else:
            raise AssertionError("unknown pid accepted")


if __name__ == "__main__":
    sys.exit(run([v for k, v in sorted(globals().items()) if k.startswith("test_")]))
