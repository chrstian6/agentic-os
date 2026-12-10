"""Which session is editing which files, shared by every session and worktree of one repo.

A claim is a recent successful write. The store lives in the git common dir, so a worktree
and its main checkout read the same file, and paths are kept relative to each checkout's
top level so the same file in two worktrees compares equal.
"""
import json
import os
import subprocess
import time

TTL = 2 * 3600            # a file counts as claimed for 2h after its last edit
MAX_FILES = 50            # per session, newest kept


def _repo(cwd):
    """(claims file, checkout top, branch) or None outside git."""
    try:
        r = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir",
                            "--show-toplevel", "--abbrev-ref", "HEAD"],
                           cwd=cwd or None, capture_output=True, text=True, timeout=2)
        if r.returncode:
            return None
        common, top, branch = (r.stdout.strip().splitlines() + ["", "", ""])[:3]
        if not common or not top:
            return None
        return os.path.join(common, "aos-claims.json"), os.path.realpath(top), branch
    except Exception:
        return None


def _load(path):
    try:
        with open(path) as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (IOError, OSError, ValueError):
        return {}


def _live(data, now):
    """Drop expired files and empty sessions."""
    out = {}
    for sid, c in data.items():
        if not isinstance(c, dict) or not isinstance(c.get("files"), dict):
            continue
        files = {f: t for f, t in c["files"].items()
                 if isinstance(t, (int, float)) and now - t < TTL}
        if files:
            out[sid] = dict(c, files=files)
    return out


def _rel(top, path):
    full = os.path.realpath(path if os.path.isabs(path) else os.path.join(top, path))
    rel = os.path.relpath(full, top)
    return None if rel.startswith("..") else rel


def record(cwd, sid, path, now=None):
    """Remember that session `sid` just wrote `path`."""
    repo = _repo(cwd)
    if not repo or not sid or not path:
        return
    store, top, branch = repo
    rel = _rel(top, path)
    if not rel:
        return
    now = now or time.time()
    # ponytail: read-modify-write with no lock; two writes in the same instant can drop one
    # claim, which the next edit restores. Add flock if claims start going missing.
    data = _live(_load(store), now)
    mine = data.get(sid) or {"files": {}}
    mine["files"][rel] = now
    mine["files"] = dict(sorted(mine["files"].items(), key=lambda kv: kv[1])[-MAX_FILES:])
    mine.update(top=top, branch=branch, at=now)
    data[sid] = mine
    with open(store + ".tmp", "w") as fh:
        json.dump(data, fh)
    os.replace(store + ".tmp", store)


def others(cwd, sid, now=None):
    """Live claims of every session except `sid`, newest first."""
    repo = _repo(cwd)
    if not repo:
        return []
    data = _live(_load(repo[0]), now or time.time())
    rows = [dict(c, session=s) for s, c in data.items() if s != sid]
    return sorted(rows, key=lambda c: -c.get("at", 0))


def conflict(cwd, sid, path, now=None):
    """Other sessions that edited `path` (in any worktree of this repo) within the TTL."""
    repo = _repo(cwd)
    rel = repo and _rel(repo[1], path)
    if not rel:
        return []
    return [c for c in others(cwd, sid, now) if rel in c["files"]]


def describe(c, now=None):
    mins = int(((now or time.time()) - c.get("at", 0)) // 60)
    return "session %s on %s in %s, %dm ago" % (str(c["session"])[:8], c.get("branch") or "?",
                                               c.get("top") or "?", mins)


def warning(cwd, sid, path):
    hits = conflict(cwd, sid, path)
    if not hits:
        return ""
    rel = _rel(_repo(cwd)[1], path)
    return ("[agentic-os claims] %s was edited by another session (%s). This is a warning, "
            "not a block. Before editing it, find that session with ListAgents and ask it "
            "with SendMessage, or tell the owner." % (rel, "; ".join(describe(c) for c in hits)))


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
