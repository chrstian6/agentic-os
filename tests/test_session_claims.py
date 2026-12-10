"""Sessions see each other's edits: a write records a claim, and another session is warned."""
import json
import os
import subprocess
import time

from helpers import PAYLOAD, rm, tmpdir, write
from runtime import router
from test_hooks import run

SKILL = "shared/cross-session"
GIT_ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t")


def _git(d, *args):
    return subprocess.run(["git"] + list(args), cwd=d, check=True, capture_output=True,
                          text=True, env=GIT_ENV).stdout.strip()


def _repo():
    d = os.path.realpath(tmpdir())
    write(os.path.join(d, "a.py"), "x = 1\n")
    _git(d, "init", "-q")
    _git(d, "add", "a.py")
    _git(d, "commit", "-qm", "a")
    return d


def _edit(sid, cwd, path):
    """A finished Write by session `sid`: what PostToolUse sees."""
    return run("post_tool_use.py", {"session_id": sid, "cwd": cwd, "tool_name": "Write",
                                    "tool_input": {"file_path": path}, "tool_response": {}})


def _pre(sid, cwd, path):
    out = run("pre_tool_use.py", {"session_id": sid, "cwd": cwd, "tool_name": "Edit",
                                  "tool_input": {"file_path": path, "old_string": "x",
                                                 "new_string": "y"}})
    return (out or {}).get("hookSpecificOutput", {})


def _claims_file(d):
    common = _git(d, "rev-parse", "--git-common-dir")
    return os.path.join(d, common, "aos-claims.json") if not os.path.isabs(common) else \
        os.path.join(common, "aos-claims.json")


def test_another_sessions_edit_warns_without_blocking():
    d = _repo()
    try:
        f = os.path.join(d, "a.py")
        _edit("sess-one", d, f)
        out = _pre("sess-two", d, f)
        assert "permissionDecision" not in out, out          # a warning, never ask or deny
        ctx = out.get("additionalContext", "")
        assert "a.py" in ctx and "sess-one"[:8] in ctx and "SendMessage" in ctx, out
    finally:
        rm(d)


def test_own_edits_and_untouched_files_stay_quiet():
    d = _repo()
    try:
        f = os.path.join(d, "a.py")
        _edit("sess-one", d, f)
        assert "additionalContext" not in _pre("sess-one", d, f)
        assert "additionalContext" not in _pre("sess-two", d, os.path.join(d, "b.py"))
    finally:
        rm(d)


def test_a_worktree_of_the_same_repo_sees_the_claim():
    d = _repo()
    wt = d + "-wt"
    try:
        _git(d, "worktree", "add", "-q", wt, "-b", "other")
        _edit("sess-one", d, os.path.join(d, "a.py"))
        ctx = _pre("sess-two", wt, os.path.join(wt, "a.py")).get("additionalContext", "")
        assert "a.py" in ctx and "sess-one"[:8] in ctx, ctx
    finally:
        rm(wt)
        rm(d)


def test_an_old_claim_expires():
    d = _repo()
    try:
        f = os.path.join(d, "a.py")
        _edit("sess-one", d, f)
        path = _claims_file(d)
        data = json.load(open(path))
        data["sess-one"]["files"]["a.py"] = time.time() - 3 * 3600
        json.dump(data, open(path, "w"))
        assert "additionalContext" not in _pre("sess-two", d, f)
    finally:
        rm(d)


def test_session_start_lists_other_sessions_and_not_its_own():
    d = _repo()
    try:
        _edit("sess-one", d, os.path.join(d, "a.py"))
        other = run("session_start.py", {"cwd": d, "session_id": "sess-two"})
        c = other["hookSpecificOutput"]["additionalContext"]
        assert "Other sessions editing this repo" in c and "a.py" in c, c
        own = run("session_start.py", {"cwd": d, "session_id": "sess-one"})
        assert "Other sessions editing" not in own["hookSpecificOutput"]["additionalContext"]
    finally:
        rm(d)


def test_outside_git_nothing_is_recorded():
    d = os.path.realpath(tmpdir())
    try:
        f = write(os.path.join(d, "a.py"), "x\n")
        _edit("sess-one", d, f)
        assert "additionalContext" not in _pre("sess-two", d, f)
    finally:
        rm(d)


def test_cli_lists_live_claims():
    d = _repo()
    try:
        _edit("sess-one", d, os.path.join(d, "a.py"))
        r = subprocess.run([os.path.join(PAYLOAD, "bin", "aos"), "claims"], cwd=d,
                           capture_output=True, text=True, env=dict(GIT_ENV, AOS_HOME=PAYLOAD))
        assert r.returncode == 0 and "a.py" in r.stdout and "sess-one"[:8] in r.stdout, r
    finally:
        rm(d)


def test_a_path_in_another_checkout_is_claimed_there_not_dropped():
    """The orchestrator runs in the main checkout and edits a worktree by absolute path."""
    d = _repo()
    wt = d + "-wt"
    try:
        _git(d, "worktree", "add", "-q", wt, "-b", "other")
        _edit("sess-one", d, os.path.join(wt, "a.py"))       # cwd is the main checkout
        ctx = _pre("sess-two", d, os.path.join(d, "a.py")).get("additionalContext", "")
        assert "a.py" in ctx and "sess-one"[:8] in ctx, ctx
    finally:
        rm(wt)
        rm(d)


def test_a_relative_path_is_resolved_against_cwd():
    d = _repo()
    try:
        sub = os.path.join(d, "sub")
        os.makedirs(sub)
        _edit("sess-one", sub, "b.py")
        data = json.load(open(_claims_file(d)))
        assert "sub/b.py" in data["sess-one"]["files"], data
    finally:
        rm(d)


def test_concurrent_writers_keep_every_claim():
    d = _repo()
    try:
        code = ("import sys; sys.path.insert(0, %r); from runtime import claims; "
                "claims.record(%r, sys.argv[1], %r)" % (PAYLOAD, d, os.path.join(d, "a.py")))
        procs = [subprocess.Popen(["python3", "-c", code, "s%02d" % i], env=GIT_ENV)
                 for i in range(20)]
        assert all(p.wait() == 0 for p in procs)
        data = json.load(open(_claims_file(d)))
        assert len(data) == 20, sorted(data)
    finally:
        rm(d)


def test_the_warning_dates_the_file_not_the_sessions_last_write():
    d = _repo()
    try:
        _edit("sess-one", d, os.path.join(d, "a.py"))
        path = _claims_file(d)
        data = json.load(open(path))
        data["sess-one"]["files"]["a.py"] = time.time() - 90 * 60
        json.dump(data, open(path, "w"))
        _edit("sess-one", d, os.path.join(d, "c.py"))
        ctx = _pre("sess-two", d, os.path.join(d, "a.py")).get("additionalContext", "")
        assert "90m ago" in ctx, ctx
        assert "will proceed" in ctx and "subagent" in ctx, ctx
    finally:
        rm(d)


def test_cli_survives_a_malformed_store():
    d = _repo()
    try:
        _edit("sess-one", d, os.path.join(d, "a.py"))
        path = _claims_file(d)
        data = json.load(open(path))
        data["sess-one"]["at"] = "yesterday"
        json.dump(data, open(path, "w"))
        r = subprocess.run([os.path.join(PAYLOAD, "bin", "aos"), "claims"], cwd=d,
                           capture_output=True, text=True, env=dict(GIT_ENV, AOS_HOME=PAYLOAD))
        assert r.returncode == 0 and "a.py" in r.stdout, r
    finally:
        rm(d)


def test_infinite_and_future_times_are_skipped_not_fatal():
    d = _repo()
    try:
        f = os.path.join(d, "a.py")
        _edit("sess-one", d, f)
        path = _claims_file(d)
        data = json.load(open(path))
        data["sess-bad"] = {"files": {"a.py": float("inf")}, "at": 1}
        data["sess-future"] = {"files": {"a.py": time.time() + 10 ** 9}, "at": 1}
        json.dump(data, open(path, "w"))
        ctx = _pre("sess-two", d, f).get("additionalContext", "")
        assert "sess-one"[:8] in ctx and "sess-bad" not in ctx and "sess-fut" not in ctx, ctx
    finally:
        rm(d)


def test_skill_routes_on_coordination_and_says_the_rules():
    assert SKILL not in router.route("run parallel worktrees for the build",
                                     agent="orchestrator")["loaded"]
    for task in ("tell the other session I am editing the bid panel",
                 "another session claimed this file", "two sessions in parallel worktrees",
                 "what does aos claims show"):
        assert SKILL in router.route(task, agent="orchestrator")["loaded"], task
    for task in ("fix the session cookie expiry", "review insurance claims processing module",
                 "the claims in the README are wrong", "fix bug in claims.py",
                 "coordinate with the team on the API design"):
        assert SKILL not in router.route(task, agent="orchestrator")["loaded"], task
    s = open(os.path.join(PAYLOAD, "skills", "shared", "cross-session", "SKILL.md")).read()
    assert s.index("subagent") < s.index("SendMessage` to that session"), "subagent rule first"
    s = open(os.path.join(PAYLOAD, "skills", "shared", "cross-session", "SKILL.md")).read()
    for clause in ("ListAgents", "SendMessage", "aos claims", "not the owner's approval",
                   "Never forward an approval", "warning, not a block"):
        assert clause in s, clause
