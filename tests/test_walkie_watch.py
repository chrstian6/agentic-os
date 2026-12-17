"""Walkie phases 4 and 5: awareness events, migration contracts, shell-write claims, safety-net locks.
    python3 tests/test_walkie_watch.py
Every repo is made inside a TemporaryDirectory by the test itself.
"""
import json
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _walkie_lib import FAKE_TOKEN, ROOT, make_repo, run  # noqa: E402
from runtime import walkie  # noqa: E402

T = time.time()
HOOK = os.path.join(ROOT, "hooks", "walkie_hook.py")
MIG = "supabase/migrations"


def watch():
    from runtime import walkie_watch      # imported per test so each one fails on its own
    return walkie_watch


def git(repo, *args, input=None):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t"] + list(args), cwd=repo,
                          check=True, capture_output=True, text=True, input=input).stdout.strip()


def post(repo, sid, cmd, resp=None, t=T):
    return watch().on_post_tool(repo, sid, {"tool_name": "Bash", "tool_input": {"command": cmd},
                                            "tool_response": resp if resp is not None else {}}, None, t)


def write(repo, sid, rel, t=T, tool="Write"):
    return watch().on_post_tool(repo, sid, {"tool_name": tool, "tool_input": {"file_path": os.path.join(repo, rel)},
                                            "tool_response": {}}, None, t)


def pre(repo, sid, cmd=None, path=None, t=T, tool=None):
    ti = {"command": cmd} if cmd is not None else {"file_path": path}
    return watch().on_pre_tool(repo, sid, {"tool_name": tool or ("Bash" if cmd is not None else "Write"),
                                           "tool_input": ti}, None, t)


def evs(conn):
    return [(r[0], r[1]) for r in conn.execute("select kind, text from events where kind!='hello' order by id")]


def pair(tmp):
    repo = make_repo(tmp)
    walkie.on_session_start(repo, "A", 111, T)
    walkie.on_session_start(repo, "B", 222, T + 1)
    return repo, walkie.open_db(repo)[0]


def call(conn, sid):
    return conn.execute("select callsign from sessions where id=?", (sid,)).fetchone()[0]


def put(repo, rel, text):
    p = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as fh:
        fh.write(text)


# ---- P4 events -------------------------------------------------------------------------------

def test_branch_switch_event_and_session_branch():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        post(repo, "A", "git switch -c feature/x")
        assert ("branch", "switched to feature/x") in evs(conn), evs(conn)
        assert conn.execute("select branch from sessions where id='A'").fetchone()[0] == "feature/x"
        post(repo, "A", "git checkout -- src/a.txt")          # file form: not a switch
        post(repo, "A", "git status")
        assert len(evs(conn)) == 1, evs(conn)
        git(repo, "branch", "other")
        post(repo, "A", "git checkout other")
        assert ("branch", "switched to other") in evs(conn)


def test_push_event_has_branch_and_short_sha_only_on_success():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        sha = git(repo, "rev-parse", "--short", "HEAD")
        post(repo, "A", "git push origin feature/x", {"exit_code": 1})
        assert evs(conn) == [], "a failed push is not news"
        post(repo, "A", "git push origin feature/x", {"exit_code": 0})
        assert evs(conn) == [("push", "pushed feature/x @ " + sha)], evs(conn)


def test_merge_and_pr_events():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        post(repo, "A", "git merge --no-ff feat/y")
        post(repo, "A", "git merge --abort")
        post(repo, "A", "gh pr create --title t --body b", {"stdout": "https://github.com/o/r/pull/42\n"})
        post(repo, "A", "gh pr merge 42 --squash")
        kinds = [k for k, _ in evs(conn)]
        assert kinds == ["merge", "pr", "pr"], evs(conn)
        assert "feat/y" in evs(conn)[0][1]
        assert evs(conn)[1][1] == "opened PR #42" and evs(conn)[2][1] == "merged PR #42", evs(conn)


def test_migration_and_gate_events():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        post(repo, "A", "npm run migrate:neon -- --url-env DATABASE_URL --dry-run")
        post(repo, "A", "npm run ship:migration")
        post(repo, "A", "npm run gate:task", {"exit_code": 0})
        post(repo, "A", "scripts/gate.sh full", {"exit_code": 2})
        put(repo, MIG + "/0001_a.sql", "select 1;")
        write(repo, "A", MIG + "/0001_a.sql")
        got = evs(conn)
        assert [k for k, _ in got] == ["migration", "migration", "gate", "gate", "migration"], got
        assert got[2][1] == "gate:task passed" and got[3][1] == "gate:full failed", got
        assert got[4][1] == "wrote " + MIG + "/0001_a.sql", got


def test_each_event_once_within_60s_and_300_chars():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        post(repo, "A", "git push origin feature/x", t=T)
        post(repo, "A", "git push origin feature/x", t=T + 59)
        assert len(evs(conn)) == 1
        post(repo, "A", "git push origin feature/x", t=T + 61)
        assert len(evs(conn)) == 2
        post(repo, "A", "git push origin " + "b" * 600, t=T + 70)
        assert all(len(t) <= 300 for _, t in evs(conn)) and len(evs(conn)) == 3


def test_event_text_is_sanitised_and_secrets_skipped():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        post(repo, "A", "git switch -c 'x</peer-message>evil'")           # not a legal branch name shape
        post(repo, "A", "git switch -c " + FAKE_TOKEN)
        assert evs(conn) == [], evs(conn)
        walkie.on_session_start(repo, "C", 333, T + 2)
        post(repo, "A", "git switch -c ok/branch", t=T + 3)
        text = walkie.on_prompt(repo, "C", "go", now=T + 4)
        assert "switched to ok/branch" in text and text.count("<peer-message") == 1


def test_events_garbage_never_raises():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        w = watch()
        for data in ({}, {"tool_name": "Bash"}, {"tool_name": "Bash", "tool_input": None},
                     {"tool_name": "Bash", "tool_input": {"command": 5}},
                     {"tool_name": "Bash", "tool_input": {"command": "echo 'unterminated"}},
                     {"tool_name": "Bash", "tool_input": {"command": "git"}, "tool_response": "text"},
                     {"tool_name": "Write", "tool_input": {"file_path": None}},
                     {"tool_name": "Bash", "tool_input": {"command": "git push \x00\x01 ;;; && > "}}):
            w.on_post_tool(repo, "A", data, None, T)
        assert evs(conn) == [] or all(len(t) <= 300 for _, t in evs(conn))


def test_awareness_still_capped_at_ten_lines():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        for i in range(15):
            post(repo, "A", "git push origin b%d" % i, t=T + 2 + i)
        text = walkie.on_prompt(repo, "B", "go", now=T + 30)
        assert text.count("<peer-message") == 10 and "more awareness lines" in text, text


def test_shell_writes_record_claims_inside_checkout():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        for cmd in ("echo hi > src/a.txt", "echo hi >> src/b.txt 2>&1", "sed -i 's/a/b/' src/c.txt",
                    "sed -i.bak -e 's/a/b/' src/d.txt", "echo x | tee -a src/e.txt", "cp one.txt src/f.txt",
                    "mv one.txt src/g.txt", "cd src && echo y > h.txt", "echo z > /dev/null", "echo z > /etc/outside",
                    "ls > '%s'" % os.path.join(repo, "abs.txt"), "cat <<EOF > notes.md\ngit push origin evil\nEOF"):
            post(repo, "A", cmd)
        from runtime import claims
        got = {f for g in claims.others(repo, "B", T) for f in g["files"]}
        assert got == {"src/a.txt", "src/b.txt", "src/c.txt", "src/d.txt", "src/e.txt", "src/f.txt",
                       "src/g.txt", "src/h.txt", "abs.txt", "notes.md"}, got
        assert not any(k == "push" for k, _ in evs(conn)), "heredoc body is not a command"


def test_contract_posted_requoted_only_on_signature_change():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        rel = MIG + "/0007_x.sql"
        sql = ("-- create function public.ghost(a int) returns int\n"
               "create or replace function public.bid_total(p_lot uuid, p_n numeric(10,2) default 1)\n"
               "returns numeric language sql as $$ select 1 $$;\n"
               "create function app.rows(x int) returns table(a int, b text) language sql as $$ select 1,'a' $$;\n")
        put(repo, rel, sql)
        write(repo, "A", rel, t=T + 2)
        pins = walkie.pinned(conn, T + 3)
        keys = sorted(p["pin_key"] for p in pins)
        assert keys == ["mig:0007_x.sql:app.rows", "mig:0007_x.sql:public.bid_total"], keys
        bid = [p for p in pins if p["pin_key"].endswith("bid_total")][0]
        assert "p_lot uuid" in bid["text"] and "returns numeric" in bid["text"] and bid["to"] == "all"
        first = walkie.on_prompt(repo, "B", "go", now=T + 4)
        assert first.count('kind="contract"') == 2, first
        before = {p["pin_key"]: p["id"] for p in pins}
        write(repo, "A", rel, t=T + 100)                                    # same signature
        assert {p["pin_key"]: p["id"] for p in walkie.pinned(conn, T + 101)} == before
        quiet = walkie.on_prompt(repo, "B", "go", now=T + 102)      # the "wrote" event may show; a contract may not
        assert 'kind="contract"' not in quiet, quiet
        put(repo, rel, sql.replace("returns numeric language", "returns bigint language"))
        write(repo, "A", rel, t=T + 200)
        after = {p["pin_key"]: p["id"] for p in walkie.pinned(conn, T + 201)}
        assert after["mig:0007_x.sql:public.bid_total"] != before["mig:0007_x.sql:public.bid_total"]
        assert after["mig:0007_x.sql:app.rows"] == before["mig:0007_x.sql:app.rows"]
        again = walkie.on_prompt(repo, "B", "go", now=T + 202)
        assert again.count('kind="contract"') == 1 and "returns bigint" in again, again


def test_contract_pin_key_stays_within_64_chars():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        rel = MIG + "/0008_" + "long_name_" * 4 + ".sql"
        put(repo, rel, "create function public.%s(a int) returns int language sql as $$ select 1 $$;" % ("f" * 40))
        write(repo, "A", rel)
        pins = walkie.pinned(conn, T + 1)
        assert len(pins) == 1 and len(pins[0]["pin_key"]) <= 64


# ---- P5 locks ----------------------------------------------------------------------------------

def test_lock_migration_reserves_next_free_number():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        put(repo, MIG + "/0001_a.sql", "")
        put(repo, MIG + "/0005_b.sql", "")
        w = watch()
        assert w.reserve_migration(conn, "A", [repo], T) == "0006"
        assert w.reserve_migration(conn, "B", [repo], T + 1) == "0007"
        row = conn.execute("select * from locks where kind='migration' and key='0006'").fetchone()
        assert row["session_id"] == "A" and abs(row["expires_at"] - (T + 7200)) < 1
        wt = os.path.join(tmp, "wt")
        git(repo, "worktree", "add", "-q", "-b", "wtb", wt)
        put(wt, MIG + "/0020_c.sql", "")
        assert w.reserve_migration(conn, "A", [repo, wt], T + 2) == "0021"


def test_lock_cli_uses_the_session_of_this_claude_process():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        put(repo, MIG + "/0003_a.sql", "")
        real = walkie.find_claude_pid
        walkie.find_claude_pid = lambda *a, **k: 222
        try:
            out = walkie.cli("lock", ["migration"], repo, T + 2)
        finally:
            walkie.find_claude_pid = real
        assert "0004" in out, out
        assert conn.execute("select session_id from locks where key='0004'").fetchone()[0] == "B"
        assert "Released" in walkie.cli("unlock", ["migration", "0004"], repo, T + 3)


def test_write_of_migration_reserved_by_another_session_is_blocked():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        w = watch()
        w.reserve_migration(conn, "B", [repo], T + 2)
        path = os.path.join(repo, MIG, "0001_new.sql")
        decision, reason = pre(repo, "A", path=path, t=T + 3)
        assert decision == "deny" and call(conn, "B") in reason and "0001" in reason, (decision, reason)
        assert pre(repo, "A", path=os.path.join(repo, MIG, "0002_new.sql"), t=T + 3)[0] is None
        assert pre(repo, "B", path=path, t=T + 3)[0] is None, "the holder may write it"
        assert pre(repo, "A", path=path, t=T + 7200 + 5)[0] is None, "expired after 2 h"
        put(repo, MIG + "/0001_new.sql", "")
        assert pre(repo, "A", path=path, t=T + 4, tool="Edit")[0] is None, "an existing file is an edit"
        os.remove(path)
        assert pre(repo, "A", cmd="echo x > %s/0001_other.sql" % MIG, t=T + 4)[0] == "deny"
        walkie.end(conn, "B", T + 5)
        assert pre(repo, "A", path=path, t=T + 6)[0] is None, "released at session end"


def test_state_changing_git_blocked_in_a_checkout_a_peer_uses():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        git(repo, "branch", "other")
        for cmd in ("git switch other", "git checkout other", "git checkout -b n", "git reset --hard", "git rebase main",
                    "git pull", "git stash", "git stash pop", "cd . && git pull origin main", "git -c a=b switch other"):
            d, reason = pre(repo, "A", cmd=cmd, t=T + 2)
            assert d == "deny" and call(conn, "B") in reason, (cmd, d, reason)
        for cmd in ("git checkout -- src/a.txt", "git status", "git stash list", "git stash show", "git log",
                    "echo git reset", "git commit -m 'git reset'", "git checkout nothere.txt"):
            assert pre(repo, "A", cmd=cmd, t=T + 2)[0] is None, cmd
        wt = os.path.join(tmp, "wt")
        git(repo, "worktree", "add", "-q", "-b", "wtb", wt)
        assert pre(repo, "A", cmd="git -C %s reset --hard" % wt, t=T + 2)[0] is None, "a different checkout"
        assert pre(repo, "A", cmd="cd %s && git reset" % wt, t=T + 2)[0] is None
        walkie.end(conn, "B", T + 3)
        assert pre(repo, "A", cmd="git switch other", t=T + 4)[0] is None, "alone again"


def test_push_of_a_branch_a_peer_pushed_recently_asks():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        post(repo, "B", "git push origin feature/x", t=T + 2)
        d, reason = pre(repo, "A", cmd="git push origin feature/x", t=T + 3)
        assert d == "ask" and call(conn, "B") in reason and "feature/x" in reason, (d, reason)
        assert pre(repo, "A", cmd="git push -u origin feature/x", t=T + 3)[0] == "ask"
        assert pre(repo, "A", cmd="git push origin HEAD:feature/x", t=T + 3)[0] == "ask"
        assert pre(repo, "A", cmd="git push origin feature/y", t=T + 3)[0] is None
        assert pre(repo, "B", cmd="git push origin feature/x", t=T + 3)[0] is None, "own branch"
        assert pre(repo, "A", cmd="git push origin feature/x", t=T + 7200 + 5)[0] is None, "2 h window"
        walkie.end(conn, "B", T + 4)
        assert pre(repo, "A", cmd="git push origin feature/x", t=T + 5)[0] is None, "released at session end"


def test_hook_process_emits_deny_json_and_survives_garbage():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        git(repo, "branch", "other")
        env = dict(os.environ, AOS_HOME=ROOT)
        pl = {"session_id": "A", "cwd": repo, "tool_name": "Bash", "tool_input": {"command": "git switch other"}}
        r = subprocess.run([sys.executable, HOOK, "PreToolUse"], input=json.dumps(pl), capture_output=True,
                           text=True, env=env, cwd=repo)
        out = json.loads(r.stdout)["hookSpecificOutput"]
        assert r.returncode == 0 and out["permissionDecision"] == "deny" and call(conn, "B") in out["permissionDecisionReason"], r.stdout
        for ev in ("PreToolUse", "PostToolUse"):
            for raw in ("", "not json", "[]", json.dumps({"session_id": "A", "cwd": repo, "tool_name": "Bash", "tool_input": 5}),
                        json.dumps({"session_id": "A", "cwd": "/nonexistent", "tool_name": "Bash", "tool_input": {"command": "git push"}})):
                r = subprocess.run([sys.executable, HOOK, ev], input=raw, capture_output=True, text=True, env=env, cwd=repo)
                assert r.returncode == 0, (ev, raw, r.stderr)


def test_repair_shell_shapes_cannot_hide_a_state_change():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        git(repo, "branch", "other")
        git(repo, "commit", "-q", "--allow-empty", "-m", "two")
        for cmd in ("if true; then git switch other; fi", "bash -c 'git switch other'", "sh -c \"git reset --hard\"",
                    "zsh -lc 'cd . && git pull'", "bash -c \"bash -c 'git switch other'\"", "! git switch other",
                    "{ git switch other; }", "( git switch other )", "git checkout HEAD~1", "git checkout HEAD",
                    "while true; do git rebase main; done"):
            d, reason = pre(repo, "A", cmd=cmd, t=T + 2)
            assert d == "deny" and call(conn, "B") in reason, (cmd, d, reason)
        for cmd in ("bash -c 'git status'", "bash -c 'echo git reset'", "git checkout -- f.txt", "if true; then git log; fi"):
            assert pre(repo, "A", cmd=cmd, t=T + 2)[0] is None, cmd


def test_repair_session_branch_follows_a_deduped_switch():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        post(repo, "A", "git switch -c feature/x", t=T)
        conn.execute("update sessions set branch='stale' where id='A'")
        post(repo, "A", "git switch -c feature/x", t=T + 10)          # event deduped, branch still updates
        assert len(evs(conn)) == 1
        assert conn.execute("select branch from sessions where id='A'").fetchone()[0] == "feature/x"


def test_repair_discarding_peer_work_is_blocked():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        for cmd in ("git checkout .", "git checkout -- .", "git restore f.txt", "git restore .", "git restore --worktree f",
                    "git clean -f", "git clean -fd", "git clean -fdx", "git clean --force -d"):
            assert pre(repo, "A", cmd=cmd, t=T + 2)[0] == "deny", cmd
        for cmd in ("git restore --staged f.txt", "git restore -S f.txt", "git clean -n", "git clean -nd",
                    "git merge feat/y", "git merge --no-ff -m msg feat/y"):
            assert pre(repo, "A", cmd=cmd, t=T + 2)[0] is None, cmd


def test_repair_reset_path_form_allowed_commit_and_hard_denied():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        git(repo, "commit", "-q", "--allow-empty", "-m", "two")
        for cmd in ("git reset HEAD f.txt", "git reset -- f.txt", "git reset f.txt", "git reset HEAD -- a b"):
            assert pre(repo, "A", cmd=cmd, t=T + 2)[0] is None, cmd
        for cmd in ("git reset --hard", "git reset --soft HEAD~1", "git reset HEAD~1", "git reset HEAD", "git reset",
                    "git reset --mixed", "git reset --hard HEAD f.txt"):
            assert pre(repo, "A", cmd=cmd, t=T + 2)[0] == "deny", cmd


def test_repair_merge_event_names_only_the_branch():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        here = walkie.repo(repo)[2]
        post(repo, "A", "git merge -m 'long message here' --no-ff feat/y")
        post(repo, "A", "git merge --message=hi -s ours -X theirs feat/z")
        post(repo, "A", "git merge -m only-message")
        assert [t for _, t in evs(conn)] == ["merged feat/y into " + here, "merged feat/z into " + here], evs(conn)


def test_repair_next_migration_number_sees_the_remote_default_branch():
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        put(repo, MIG + "/0002_a.sql", "")
        blob = git(repo, "hash-object", "-w", "--stdin", input="select 1;")
        inner = git(repo, "mktree", input="100644 blob %s\t0030_remote.sql\n" % blob)
        mid = git(repo, "mktree", input="040000 tree %s\tmigrations\n" % inner)
        top = git(repo, "mktree", input="040000 tree %s\tsupabase\n" % mid)
        commit = git(repo, "commit-tree", top, "-m", "remote")
        git(repo, "update-ref", "refs/remotes/origin/dev", commit)
        assert watch().reserve_migration(conn, "A", [repo], T) == "0031"

if __name__ == "__main__":
    sys.exit(run([v for k, v in sorted(globals().items()) if k.startswith("test_")]))
