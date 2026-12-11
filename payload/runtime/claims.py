"""Which session is editing which files, shared by every session and worktree of one repo.

A claim is a recent successful write. The store lives in the git common dir, so a worktree
and its main checkout read the same file, and paths are kept relative to each checkout's
top level so the same file in two worktrees compares equal. The repo is found from the
edited file's own folder, not the session's cwd: an orchestrator in the main checkout
edits a worktree by absolute path.
"""
import json
import os
import subprocess
import time

try:
    import fcntl
except ImportError:          # Windows: no flock
    fcntl = None

TTL = 2 * 3600            # a file counts as claimed for 2h after its last edit
MAX_FILES = 50            # per session, newest kept


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _repo(where):
    """(claims file, checkout top, branch) for the repo holding folder `where`, or None."""
    d = os.path.abspath(where or os.getcwd())
    while d and not os.path.isdir(d):          # a new file's folder may not exist yet
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent
    try:
        r = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir",
                            "--show-toplevel", "--abbrev-ref", "HEAD"],
                           cwd=d, capture_output=True, text=True, timeout=2)
        if r.returncode:
            return None
        common, top, branch = (r.stdout.strip().splitlines() + ["", "", ""])[:3]
        if not common or not top:
            return None
        return os.path.join(common, "aos-claims.json"), os.path.realpath(top), branch
    except Exception:
        return None


def _locate(cwd, path):
    """(repo, repo-relative path) for a file, or (None, None)."""
    if not path:
        return None, None
    full = os.path.realpath(path if os.path.isabs(path)
                            else os.path.join(cwd or os.getcwd(), path))
    repo = _repo(os.path.dirname(full))
    if not repo:
        return None, None
    rel = os.path.relpath(full, repo[1])
    if rel == os.pardir or rel.startswith(os.pardir + os.sep):
        return None, None
    return repo, rel


def _load(path):
    try:
        with open(path) as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (IOError, OSError, ValueError):
        return {}


def _live(data, now):
    """Drop expired files, malformed entries and empty sessions."""
    out = {}
    for sid, c in data.items():
        if not isinstance(c, dict) or not isinstance(c.get("files"), dict):
            continue
        files = {f: t for f, t in c["files"].items() if _num(t) and 0 <= now - t < TTL}
        if files:
            out[sid] = dict(c, files=files, at=max(files.values()))
    return out


def record(cwd, sid, path, now=None):
    """Remember that session `sid` just wrote `path`."""
    repo, rel = _locate(cwd, path)
    if not repo or not sid:
        return
    store, top, branch = repo
    # Every session and worktree writes this one file: serialise the read-modify-write.
    with open(store + ".lock", "a") as lock:
        if fcntl:
            fcntl.flock(lock, fcntl.LOCK_EX)
        # ponytail: no lock on Windows; add msvcrt.locking if claims run there.
        # Read the clock under the lock: a writer that waited must not see the
        # entries written while it waited as "in the future" and drop them.
        now = now or time.time()
        data = _live(_load(store), now)
        mine = data.get(sid) or {"files": {}}
        mine["files"][rel] = now
        mine["files"] = dict(sorted(mine["files"].items(), key=lambda kv: kv[1])[-MAX_FILES:])
        mine.update(top=top, branch=branch, at=now)
        data[sid] = mine
        tmp = "%s.%d.tmp" % (store, os.getpid())
        with open(tmp, "w") as fh:
            json.dump(data, fh)
        os.replace(tmp, store)


def _others(repo, sid, now=None):
    if not repo:
        return []
    data = _live(_load(repo[0]), now or time.time())
    rows = [dict(c, session=s) for s, c in data.items() if s != sid]
    return sorted(rows, key=lambda c: -c["at"])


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
