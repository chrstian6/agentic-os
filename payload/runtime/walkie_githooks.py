"""Walkie phase 6: git hooks for the owner's own commands.

`aos walkie git-hooks install` puts post-checkout, post-merge and pre-push stubs into the repo's
hooks folder (core.hooksPath when set, else the git common dir's hooks). A hook that already exists
is renamed to <name>.pre-walkie and run first by the stub, so the owner's hooks keep working and
pre-push keeps its veto. `uninstall` puts every original back byte for byte.
"""
import os
import shlex
import time

from . import walkie, walkie_watch

MARK = "# walkie-managed"
NAMES = ("post-checkout", "post-merge", "pre-push")
KINDS = ("branch", "merge", "push")
KEEP = ".pre-walkie"

# A Claude Code session's own git commands (CLAUDECODE is set in its Bash tool) already reach walkie through
# the session's hooks; only the owner's terminal commands post here, as "owner".
# Posting is best effort by design: a walkie failure must never fail the owner's git command.
_POST = '"$AOS" walkie event %s %s >/dev/null 2>&1 || true'

_HEAD = """#!/bin/sh
%s: installed by `aos walkie git-hooks install`, removed by `uninstall`.
ORIG="$0%s"
AOS=%s
""" % (MARK, KEEP, "%s")

_BODY = {
    "post-checkout": """RC=0
if [ -x "$ORIG" ]; then "$ORIG" "$@"; RC=$?; fi
if [ -z "$CLAUDECODE" ] && [ "$3" = 1 ]; then
  BR=$(git rev-parse --abbrev-ref HEAD 2>/dev/null)
  [ -n "$BR" ] && """ + _POST % ("branch", '"switched to $BR"') + """
fi
exit $RC
""",
    "post-merge": """RC=0
if [ -x "$ORIG" ]; then "$ORIG" "$@"; RC=$?; fi
if [ -z "$CLAUDECODE" ]; then
  BR=$(git rev-parse --abbrev-ref HEAD 2>/dev/null)
  [ -n "$BR" ] && """ + _POST % ("merge", '"merged into $BR"') + """
fi
exit $RC
""",
    "pre-push": """TMP=$(mktemp 2>/dev/null) || TMP=""
if [ -z "$TMP" ]; then
  [ -x "$ORIG" ] && exec "$ORIG" "$@"
  exit 0
fi
cat > "$TMP"
if [ -x "$ORIG" ]; then
  "$ORIG" "$@" < "$TMP"
  RC=$?
  if [ "$RC" -ne 0 ]; then rm -f "$TMP"; exit "$RC"; fi
fi
N=0
[ -n "$CLAUDECODE" ] && : > "$TMP"
while read -r LREF LSHA RREF RSHA; do
  case "$LSHA" in ""|0000000*) continue ;; esac
  N=$((N + 1)); [ "$N" -gt 3 ] && break
  SHORT=$(printf '%.7s' "$LSHA")
  """ + _POST % ("push", '"pushing ${RREF#refs/heads/} @ $SHORT"') + """
done < "$TMP"
rm -f "$TMP"
exit 0
""",
}


def stub(name):
    return _HEAD % shlex.quote(os.path.join(walkie.ROOT, "bin", "aos")) + _BODY[name]


def hooks_dir(cwd):
    top = walkie_watch._git(cwd, "rev-parse", "--show-toplevel")
    common = walkie_watch._git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not top or not common:
        raise walkie.WalkieError("not inside a git repository")
    custom = walkie_watch._git(cwd, "config", "--get", "core.hooksPath")
    if custom:
        custom = os.path.expanduser(custom)
        return custom if os.path.isabs(custom) else os.path.join(top, custom)
    return os.path.join(common, "hooks")


def _ours(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return MARK in fh.read(512)
    except OSError:
        return False


def install(cwd):
    d = hooks_dir(cwd)
    for n in NAMES:                                    # refuse before changing anything
        p = os.path.join(d, n)
        if os.path.lexists(p) and not _ours(p) and os.path.lexists(p + KEEP):
            raise walkie.WalkieError("%s and %s%s both exist; resolve by hand first" % (p, n, KEEP))
    os.makedirs(d, exist_ok=True)
    chained = []
    for n in NAMES:
        p = os.path.join(d, n)
        if os.path.lexists(p) and not _ours(p):
            os.rename(p, p + KEEP)
            chained.append(n)
        tmp = p + ".walkie-tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(stub(n))
        os.chmod(tmp, 0o755)
        os.replace(tmp, p)
    return "Installed walkie git hooks in %s%s." % (d, " (chained: %s)" % ", ".join(chained) if chained else "")


def uninstall(cwd):
    d = hooks_dir(cwd)
    restored = removed = 0
    for n in NAMES:
        p = os.path.join(d, n)
        if os.path.lexists(p) and _ours(p):
            os.remove(p)
            removed += 1
        if not os.path.lexists(p) and os.path.lexists(p + KEEP):
            os.rename(p + KEEP, p)
            restored += 1
    return "Removed %d walkie git hook(s), restored %d original(s) in %s." % (removed, restored, d)


def cli(args, cwd):
    if args[:1] == ["install"]:
        return install(cwd)
    if args[:1] == ["uninstall"]:
        return uninstall(cwd)
    return "usage: aos walkie git-hooks install|uninstall"


def cli_event(conn, top, branch, args, now=None):
    """`aos walkie event <kind> <text...>`: an awareness event from the owner's own git command."""
    now = now or time.time()
    if not args or args[0] not in KINDS:
        return "event kind must be one of %s" % ", ".join(KINDS)
    # The owner has no session of their own: a row that is never live, so it shows as a sender and not as a peer.
    conn.execute("insert or replace into sessions(id, callsign, checkout, branch, claude_pid, started_at, "
                 "last_seen, muted, ended_at, event_cursor, task) values('owner','owner',?,?,null,?,?,'[]',?,0,null)",
                 (top, branch, now, now, now))
    ok = walkie_watch.post_event(conn, "owner", args[0], " ".join(args[1:]), now)
    return "Posted." if ok else "Not posted (empty, secret-like or repeated)."
