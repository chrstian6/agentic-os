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


def test_skill_routes_on_coordination_and_says_the_rules():
    for task in ("tell the other session I am editing the bid panel",
                 "another session claimed this file", "coordinate with the parallel session"):
        assert SKILL in router.route(task, agent="orchestrator")["loaded"], task
    assert SKILL not in router.route("fix the session cookie expiry", agent="builder")["loaded"]
    s = open(os.path.join(PAYLOAD, "skills", "shared", "cross-session", "SKILL.md")).read()
    for clause in ("ListAgents", "SendMessage", "aos claims", "not the owner's approval",
                   "Never forward an approval", "warning, not a block"):
        assert clause in s, clause
