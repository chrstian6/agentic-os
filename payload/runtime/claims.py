"""Which session is editing which files, shared by every session and worktree of one repo.

A claim is a recent successful write. The store is the `claims` table of the walkie DB in the
git common dir (runtime/walkie.py), so a worktree and its main checkout read the same rows, and
paths are kept relative to each checkout's top level so the same file in two worktrees compares
equal. The repo is found from the edited file's own folder, not the session's cwd: an
orchestrator in the main checkout edits a worktree by absolute path.
"""
import os
import time

from . import walkie

TTL = 2 * 3600            # a file counts as claimed for 2h after its last edit
MAX_FILES = 50            # per session, newest kept

_repo = walkie.repo
_locate = walkie.locate


def record(cwd, sid, path, now=None):
    """Remember that session `sid` just wrote `path`."""
    repo, rel = _locate(cwd, path)
    if not repo or not sid:
        return
    common, top, branch = repo
    walkie.record_claim(walkie.connect(common), sid, top, branch, rel, now or time.time(), TTL, MAX_FILES)


def _others(repo, sid, now=None):
    if not repo:
        return []
    return walkie.claim_groups(walkie.connect(repo[0]), sid, now or time.time(), TTL)


def others(cwd, sid, now=None):
    """Live claims of every session except `sid` in the repo at `cwd`, newest first."""
    return _others(_repo(cwd), sid, now)


def describe(c, when=None, now=None):
    mins = int(((now or time.time()) - (when or c["at"])) // 60)
    return "session %s on %s in %s, %dm ago" % (str(c["session"])[:8], c.get("branch") or "?",
                                               c.get("top") or "?", mins)


def warning(cwd, sid, path):
    """The text added before an edit to a file another session wrote within the TTL."""
    repo, rel = _locate(cwd, path)
    hits = [c for c in _others(repo, sid) if rel in c["files"]]
    if not hits:
        return ""
    who = "; ".join(describe(c, c["files"][rel]) for c in hits)
    return ("[agentic-os claims] %s was edited by another session (%s). This edit will "
            "proceed: the claim is a warning, not a block. Before any further edit to it, find "
            "that session with ListAgents and ask it with SendMessage, or tell the owner. A "
            "subagent has no SendMessage: it reports this to the session that dispatched it."
            % (rel, who))


def summary(cwd, sid, limit=3):
    rows = others(cwd, sid)
    if not rows:
        return ""
    parts = []
    for c in rows[:limit]:
        files = sorted(c["files"], key=lambda f: -c["files"][f])
        more = " (+%d)" % (len(files) - 5) if len(files) > 5 else ""
        parts.append("%s: %s%s" % (describe(c), ", ".join(files[:5]), more))
    return ("Other sessions editing this repo (last 2h): %s. Message that session "
            "(ListAgents, SendMessage) before editing the same files; `aos claims` lists all."
            % "; ".join(parts))
