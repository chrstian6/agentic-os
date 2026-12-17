"""Walkie phases 4 and 5: awareness events, migration contracts, shell-write claims, safety-net locks.

Everything here reads the hook payload only. Shell commands are parsed conservatively with shlex:
a command that does not parse is skipped, never guessed at, and nothing here may raise into a hook.
"""
import fnmatch
import glob
import hashlib
import os
import re
import shlex
import subprocess
import time

from . import walkie

LOCK_SECONDS = 2 * 3600
DEDUPE_SECONDS = 60
MAX_SHELL_WRITES = 20
BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/@+-]*$")
STATE_GIT = ("switch", "checkout", "reset", "rebase", "pull", "stash")
WRAPPERS = ("env", "sudo", "command", "nohup", "time", "exec", "nice",
            "if", "then", "do", "else", "elif", "while", "until", "!", "{", "}")
MAX_SHELL_DEPTH = 3
MODE_RESETS = ("--hard", "--soft", "--mixed", "--merge", "--keep")
MERGE_VALUE_FLAGS = ("-m", "-F", "-s", "-X", "--message", "--file", "--strategy", "--strategy-option")
ASSIGN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
HEREDOC_RE = re.compile(r"(?<!<)<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
GLOBBY = "*?[$`"


# ---- shell parsing ---------------------------------------------------------------------------

def _strip_heredocs(cmd):
    out, term = [], None
    for line in cmd.split("\n"):
        if term is not None:
            if line.strip() == term:
                term = None
            continue
        m = HEREDOC_RE.search(line)
        if m:
            term = m.group(2)
            line = line[:m.start()] + line[m.end():]
        out.append(line)
    return out


def _tokens(line):
    lex = shlex.shlex(line, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""
    return list(lex)


def _segments(line):
    """[(words, redirect targets)] for one line; operators split segments."""
    segs, words, reds, toks, i = [], [], [], _tokens(line), 0
    while i < len(toks):
        t = toks[i]
        if t in (">", ">>", ">|", "&>", "&>>"):
            if i + 1 < len(toks):
                reds.append(toks[i + 1])
            i += 2
            continue
        if ("<" in t or ">" in t) and set(t) <= set("<>&|"):
            i += 2
            continue
        if t and set(t) <= set(";&|()"):
            segs.append((words, reds))
            words, reds = [], []
        elif not (t.isdigit() and i + 1 < len(toks) and ">" in toks[i + 1]):
            words.append(t)
        i += 1
    segs.append((words, reds))
    return [s for s in segs if s[0] or s[1]]


def _abs(cur, p):
    p = os.path.expanduser(p)
    return os.path.normpath(p if os.path.isabs(p) else os.path.join(cur, p))


def _plain_path(p):
    return p and not any(c in p for c in GLOBBY) and not p.startswith("/dev/")


def _writes(name, words, reds, cur):
    paths = list(reds)
    rest = words[1:]
    flags = [w for w in rest if w.startswith("-")]
    pos = [w for w in rest if not w.startswith("-")]
    if name == "tee":
        paths += pos
    elif name == "sed" and any(re.match(r"-[A-Za-z]*i", f) or f.startswith("--in-place") for f in flags):
        pos, skip = [], False
        for w in rest:
            if skip:
                skip = False
            elif w in ("-e", "-f", "--expression", "--file"):
                skip = True
            elif not w.startswith("-"):
                pos.append(w)
        explicit = any(w in ("-e", "-f", "--expression", "--file") for w in rest)
        paths += pos if explicit else pos[1:]
    elif name in ("cp", "mv") and "-t" not in flags and len(pos) >= 2:
        dest = _abs(cur, pos[-1])
        if os.path.isdir(dest):
            paths += [os.path.join(dest, os.path.basename(p.rstrip("/"))) for p in pos[:-1]]
        else:
            paths.append(pos[-1])
    return [_abs(cur, p) for p in paths if _plain_path(p)][:MAX_SHELL_WRITES]


def _git_parts(words, cur):
    i = 1
    while i < len(words) and words[i].startswith("-"):
        if words[i] == "-C" and i + 1 < len(words):
            cur = _abs(cur, words[i + 1])
            i += 2
        elif words[i] == "-c":
            i += 2
        else:
            i += 1
    if i >= len(words):
        return None, [], cur
    return words[i], words[i + 1:], cur


def parse(cmd, cwd, depth=0):
    """Actions found in a shell command: dicts with name, words, cwd, writes (and sub/args for git)."""
    acts, cur = [], cwd
    if not isinstance(cmd, str) or depth > MAX_SHELL_DEPTH:
        return acts
    for line in _strip_heredocs(cmd):
        try:
            segs = _segments(line)
        except ValueError:
            continue
        for words, reds in segs:
            while words and (ASSIGN_RE.match(words[0]) or os.path.basename(words[0]) in WRAPPERS):
                words = words[1:]
            if not words:
                continue
            name = os.path.basename(words[0])
            if name in ("bash", "sh", "zsh") and len(words) > 2 and re.match(r"-[A-Za-z]*c", words[1]):
                acts += parse(words[2], cur, depth + 1)          # the string is a script of its own
                continue
            if name in ("bash", "sh", "zsh") and len(words) > 1 and not words[1].startswith("-"):
                words, name = words[1:], os.path.basename(words[1])
            if name == "cd":
                if len(words) > 1 and "$" not in words[1]:
                    cur = _abs(cur, words[1])
                continue
            act = {"name": name, "words": words, "cwd": cur, "writes": _writes(name, words, reds, cur)}
            if name == "git":
                act["sub"], act["args"], act["cwd"] = _git_parts(words, cur)
            acts.append(act)
    return acts


def _git(cwd, *args):
    try:
        r = subprocess.run(["git"] + list(args), cwd=cwd, capture_output=True, text=True, timeout=3)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        return None


def _positional(args):
    return [a for a in args if a == "-" or not a.startswith("-")]


def _revision_known(cwd, name):
    """A commit-ish (branch, tag, sha, HEAD~1) or a remote branch git would create locally."""
    if name.startswith("-") or not name.strip():
        return False
    if _git(cwd, "rev-parse", "--verify", "--quiet", name + "^{commit}"):
        return True
    return bool(BRANCH_RE.match(name)
                and _git(cwd, "for-each-ref", "--count=1", "--format=%(refname)", "refs/remotes/*/" + name))


def switch_target(act):
    """The branch a `git switch` or branch-form `git checkout` moves to, else None."""
    sub, args, cwd = act.get("sub"), act.get("args") or [], act["cwd"]
    pos = _positional(args)
    if sub == "switch":
        return pos[0] if pos else None
    if sub == "checkout" and "--" not in args:
        if any(a in ("-b", "-B", "--orphan") for a in args):
            return pos[0] if pos else None
        if len(pos) == 1 and (pos[0] == "-" or _revision_known(cwd, pos[0])):
            return pos[0]
    return None


def _discards_work(act):
    """`checkout .`, `restore` of the working tree, `clean -f`: they throw away a peer's uncommitted files."""
    sub_, args = act.get("sub"), act.get("args") or []
    pos = _positional(args)
    if sub_ == "checkout":
        return "." in pos
    if sub_ == "restore":
        staged_only = any(a in ("--staged", "-S") for a in args) and not any(a in ("--worktree", "-W") for a in args)
        return not staged_only
    if sub_ == "clean":
        dry = any(a in ("-n", "--dry-run") or re.match(r"-[a-zA-Z]*n", a) and not a.startswith("--") for a in args)
        force = any(a == "--force" or re.match(r"-[a-zA-Z]*f", a) and not a.startswith("--") for a in args)
        return force and not dry
    return False


def _resets_work(act):
    """`reset` that moves HEAD or the tree; the path form (`reset HEAD f`, `reset -- f`) only unstages."""
    args, cwd = act.get("args") or [], act["cwd"]
    if any(a in MODE_RESETS for a in args):
        return True
    if "--" in args:
        return False
    pos = _positional(args)
    if not pos:
        return True
    return len(pos) == 1 and _revision_known(cwd, pos[0])


def changes_state(act):
    sub = act.get("sub")
    if sub in ("switch", "checkout") and switch_target(act) is not None:
        return True
    if sub in ("checkout", "restore", "clean"):
        return _discards_work(act)
    if sub == "reset":
        return _resets_work(act)
    if sub in ("switch", "checkout"):
        return False
    if sub == "stash":
        pos = _positional(act.get("args") or [])
        return not (pos and pos[0] in ("list", "show"))
    return sub in STATE_GIT


def merge_refs(args):
    refs, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a in MERGE_VALUE_FLAGS:
            skip = True
        elif a == "-" or not a.startswith("-"):
            refs.append(a)
    return refs


def push_branches(act):
    args, cwd = act.get("args") or [], act["cwd"]
    if any(a in ("--all", "--tags", "--mirror") for a in args):
        return []
    pos = _positional(args)
    current = (walkie.repo(cwd) or (0, 0, ""))[2]
    specs = pos[1:] or ([current] if current else [])
    out = []
    for s in specs:
        dst = s.lstrip("+").split(":")[-1]
        dst = current if dst == "HEAD" else dst
        dst = dst[len("refs/heads/"):] if dst.startswith("refs/heads/") else dst
        if dst and dst != "HEAD" and BRANCH_RE.match(dst) and dst not in out:
            out.append(dst)
    return out


# ---- store helpers ---------------------------------------------------------------------------

def _migrations_dir():
    return walkie.cfg()["migrations_dir"].strip("/")


def _mig_path_re():
    return re.compile(r"(?:^|/)" + re.escape(_migrations_dir()) + r"/(\d{4})_[^/]*$")


def _matches(name, patterns):
    return any(fnmatch.fnmatchcase(name, p) for p in patterns)


def post_event(conn, sid, kind, text, now):
    """One awareness event, at most 300 chars; False when refused or already posted in the last 60 s."""
    text = text[:300]
    try:
        walkie._check(text, "event")
    except walkie.WalkieError:
        return False
    with walkie.tx(conn):
        if conn.execute("select 1 from events where session_id=? and kind=? and text=? and ts>?",
                        (sid, kind, text, now - DEDUPE_SECONDS)).fetchone():
            return False
        walkie._event(conn, sid, kind, text, now)
    return True


def _holder(conn, kind, key, sid, now):
    """(live session, lock row) when a session other than `sid` holds an unexpired lock, else (None, None)."""
    row = conn.execute("select * from locks where kind=? and key=? and expires_at>? and session_id!=?",
                       (kind, key, now, sid)).fetchone()
    if not row:
        return None, None
    live = {s["id"]: s for s in walkie.live_sessions(conn, now)}
    return live.get(row["session_id"]), row


def _remote_migration_top(co):
    """Highest migration number on the remote default branch (read only; 0 when it cannot be read)."""
    if not co:
        return 0
    head = _git(co, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    top = 0
    for ref in ([head] if head else []) + walkie.cfg()["remote_branches"]:
        listing = _git(co, "ls-tree", "--name-only", ref, _migrations_dir() + "/")
        if listing is None:                      # this ref does not resolve: try the next
            continue
        for line in listing.splitlines():
            base = os.path.basename(line)
            if base[:4].isdigit():
                top = max(top, int(base[:4]))
        break
    return top


def reserve_migration(conn, sid, checkouts, now=None):
    """Reserve the next free migration number for `sid` for 2 h; returns it as NNNN."""
    now = now or time.time()
    with walkie.tx(conn):
        top = 0
        for co in checkouts:
            for f in glob.glob(os.path.join(co, _migrations_dir(), "[0-9][0-9][0-9][0-9]_*")):
                top = max(top, int(os.path.basename(f)[:4]))
        top = max(top, _remote_migration_top(checkouts[0] if checkouts else None))
        for r in conn.execute("select key from locks where kind='migration' and expires_at>?", (now,)):
            if r["key"].isdigit():
                top = max(top, int(r["key"]))
        num = "%04d" % (top + 1)
        conn.execute("insert or replace into locks values('migration', ?, ?, ?)", (num, sid, now + LOCK_SECONDS))
    return num


def cli_lock(conn, top, args, now):
    if args != ["migration"]:
        return "usage: aos walkie lock migration"
    try:
        me = walkie.identify(conn, walkie.find_claude_pid(), now)
        checkouts = {top} | {s["checkout"] for s in walkie.live_sessions(conn, now) if s["checkout"]}
        num = reserve_migration(conn, me["id"], sorted(c for c in checkouts if os.path.isdir(c)), now)
    except walkie.WalkieError as exc:
        return str(exc)
    return ("Reserved migration %s for 2 h. Create %s/%s_<name>.sql; release it early with "
            "`aos walkie unlock migration %s`." % (num, _migrations_dir(), num, num))


# ---- migration contracts ---------------------------------------------------------------------

_FN_RE = re.compile(r"\bcreate\s+(?:or\s+replace\s+)?function\s+([\w.\"]+)\s*\(", re.I)
_RET_RE = re.compile(r"\s*returns\s+", re.I)
_RET_END = re.compile(r"(.+?)(?=\s+(?:language|as|security|set|stable|immutable|volatile|strict|parallel|"
                      r"cost|rows|window|leakproof|called|not|returns|external|transform|support)\b"
                      r"|\s*;|\s*\$|\Z)", re.I | re.S)


def _balanced(s, start):
    """Index just past the ')' matching the '(' at s[start], or -1."""
    depth, quote = 0, False
    for i in range(start, len(s)):
        c = s[i]
        if c == "'":
            quote = not quote
        elif not quote:
            depth += (c == "(") - (c == ")")
            if depth == 0:
                return i + 1
    return -1


def functions(sql):
    """[(name, args, returns)] of every `create [or replace] function` in `sql`, normalised."""
    sql = re.sub(r"--[^\n]*", " ", re.sub(r"/\*.*?\*/", " ", sql, flags=re.S))
    out = []
    for m in _FN_RE.finditer(sql):
        end = _balanced(sql, m.end() - 1)
        if end < 0:
            continue
        args = sql[m.end():end - 1]
        r = _RET_RE.match(sql, end)
        if not r:
            continue
        if sql[r.end():r.end() + 5].lower() == "table":
            close = _balanced(sql, sql.find("(", r.end()))
            rtype = sql[r.end():close] if close > 0 else ""
        else:
            t = _RET_END.match(sql, r.end())
            rtype = t.group(1) if t else ""
        norm = lambda s: re.sub(r"\s+", " ", s).strip().lower()  # noqa: E731
        if rtype.strip():
            out.append((m.group(1).replace('"', "").lower(), norm(args), norm(rtype)))
    return out


def _pin_key(base, fn):
    key = "mig:%s:%s" % (base, fn)
    return key if len(key) <= 64 else "mig:" + hashlib.sha1(key.encode()).hexdigest()[:40]


def post_contracts(conn, sid, rel, sql, now):
    base = os.path.basename(rel)
    for fn, args, rtype in functions(sql):
        text = "%s(%s) returns %s" % (fn, args, rtype)
        text = text if len(text) <= 300 else text[:297] + "..."
        key = _pin_key(base, fn)
        row = conn.execute("select id, text from messages where kind='contract' and pin_key=? and expires_at>? "
                           "order by id desc limit 1", (key, now)).fetchone()
        try:
            if row and row["text"] == text:           # same signature: keep the pin alive, say nothing
                conn.execute("update messages set expires_at=? where id=?",
                             (now + walkie.cfg()["contract_pin_hours"] * 3600, row["id"]))
            else:
                walkie.say(conn, sid, "all", "contract", text, now, file_hint=rel, pin_key=key)
        except walkie.WalkieError:
            continue


# ---- PostToolUse -----------------------------------------------------------------------------

def _exit_code(resp):
    if not isinstance(resp, dict):
        return None
    for k in ("exit_code", "exitCode", "returnCode", "return_code"):
        try:
            return int(resp[k])
        except (KeyError, TypeError, ValueError):
            pass
    if resp.get("success") is False or resp.get("interrupted") is True:
        return 1
    return None


def _short(cwd, branch):
    return _git(cwd, "rev-parse", "--short", "--verify", "--quiet", branch + "^{commit}") \
        or _git(cwd, "rev-parse", "--short", "HEAD") or "?"


def _gh_number(words, resp):
    for w in words[3:]:
        if w.isdigit():
            return w
    text = ""
    if isinstance(resp, dict):
        text = "%s %s" % (resp.get("stdout") or "", resp.get("stderr") or "")
    m = re.search(r"/pull/(\d+)|#(\d+)", text)
    return (m.group(1) or m.group(2)) if m else None


def _action_events(conn, sid, act, resp, code, now):
    name, words = act["name"], act["words"]
    ok = code in (None, 0)
    if name == "git" and ok:
        target = switch_target(act)
        if target is not None:
            if target == "-":
                target = (walkie.repo(act["cwd"]) or (0, 0, ""))[2]
            if target and BRANCH_RE.match(target):
                post_event(conn, sid, "branch", "switched to " + target, now)
                conn.execute("update sessions set branch=? where id=?", (target, sid))
        elif act.get("sub") == "push":
            branches = push_branches(act)
            for b in branches:
                conn.execute("insert or replace into locks values('push', ?, ?, ?)", (b, sid, now + LOCK_SECONDS))
            if branches:
                post_event(conn, sid, "push", "pushed %s @ %s" % (branches[0], _short(act["cwd"], branches[0])), now)
        elif act.get("sub") == "merge":
            args = act.get("args") or []
            refs = merge_refs(args)
            if refs and BRANCH_RE.match(refs[0]) and not any(a in ("--abort", "--continue", "--quit") for a in args):
                here = (walkie.repo(act["cwd"]) or (0, 0, "?"))[2]
                post_event(conn, sid, "merge", "merged %s into %s" % (refs[0], here or "?"), now)
    elif name == "gh" and ok and words[1:3] == ["pr", "create"]:
        n = _gh_number(words[:2], resp)
        post_event(conn, sid, "pr", "opened PR #%s" % n if n else "opened a PR", now)
    elif name == "gh" and ok and words[1:3] == ["pr", "merge"]:
        n = _gh_number(words, resp)
        post_event(conn, sid, "pr", "merged PR #%s" % n if n else "merged a PR", now)
    else:
        conf = walkie.cfg()
        is_npm = name == "npm" and words[1:2] == ["run"]
        if name == "npm" and not is_npm:
            return
        script = ([w for w in words[2:] if not w.startswith("-")] or [""])[0] if is_npm else name
        if _matches(script, conf["migration_commands"]):
            post_event(conn, sid, "migration", "ran %s%s" % (script, "" if ok else " (failed)"), now)
        elif _matches(script, conf["gate_patterns"]):
            tier = script if is_npm else "gate:" + (([w for w in words[1:] if not w.startswith("-")] or ["?"])[0])
            verdict = "finished (exit not reported)" if code is None else ("passed" if code == 0 else "failed")
            post_event(conn, sid, "gate", "%s %s" % (tier, verdict), now)


def _file_events(conn, sid, cwd, path, now):
    found, rel = walkie.locate(cwd, path)
    if not rel or not _mig_path_re().search(rel) or not rel.endswith(".sql"):
        return
    post_event(conn, sid, "migration", "wrote " + rel, now)
    full = os.path.join(found[1], rel)
    try:
        if os.path.getsize(full) <= 1_000_000:
            with open(full, encoding="utf-8", errors="replace") as fh:
                post_contracts(conn, sid, rel, fh.read(), now)
    except OSError:
        pass


def on_post_tool(cwd, sid, data, pid=None, now=None):
    """Presence touch, then awareness events, shell-write claims and migration contracts."""
    now = now or time.time()
    opened = walkie._open(cwd)
    if not opened or not sid:
        return
    walkie._ensure(opened, sid, pid, now)
    if not isinstance(data, dict):
        return
    conn, top, _ = opened
    ti = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    tool = data.get("tool_name")
    if tool in ("Write", "Edit", "MultiEdit"):
        if isinstance(ti.get("file_path"), str):
            _file_events(conn, sid, cwd, ti["file_path"], now)
        return
    if tool != "Bash":
        return
    resp = data.get("tool_response")
    code = _exit_code(resp)
    from . import claims
    for act in parse(ti.get("command"), cwd or os.getcwd()):
        try:
            _action_events(conn, sid, act, resp, code, now)
            if code in (None, 0):
                for p in act["writes"]:
                    found, rel = walkie.locate(cwd, p)
                    if found and found[1] == top:
                        claims.record(cwd, sid, p, now)
                        _file_events(conn, sid, cwd, p, now)
        except Exception:
            continue


# ---- PreToolUse ------------------------------------------------------------------------------

def _migration_block(conn, sid, path, now):
    m = _mig_path_re().search(path.replace(os.sep, "/")) if isinstance(path, str) else None
    if not m or os.path.exists(path):
        return None
    peer, _ = _holder(conn, "migration", m.group(1), sid, now)
    if not peer:
        return None
    return ("[walkie] Migration number %s is reserved by %s. Reserve your own with `aos walkie lock migration`, "
            "or ask them first with walkie_ask." % (m.group(1), walkie._plain(peer["callsign"])))


def _bash_check(conn, sid, cmd, cwd, now):
    ask = None
    for act in parse(cmd, cwd):
        for p in act["writes"]:
            reason = _migration_block(conn, sid, p, now)
            if reason:
                return "deny", reason
        if act["name"] != "git" or not act.get("sub"):
            continue
        if changes_state(act):
            found = walkie.repo(act["cwd"])
            users = [s for s in walkie.roster(conn, now, exclude=sid) if found and s["checkout"] == found[1]]
            if users:
                return "deny", ("[walkie] %s is working in this checkout (%s). `git %s` here would move the "
                                "branch or discard its work. Use your own worktree, or ask it with walkie_ask."
                                % (walkie._plain(users[0]["callsign"]), walkie._plain(users[0]["branch"]) or "?", act["sub"]))
        elif act["sub"] == "push" and not ask:
            for b in push_branches(act):
                peer, row = _holder(conn, "push", b, sid, now)
                if peer:
                    ask = ("[walkie] %s pushed %s %d min ago. Pushing it too may overwrite or race their work; "
                           "confirm with the owner." % (walkie._plain(peer["callsign"]), walkie._plain(b),
                                                        (now - (row["expires_at"] - LOCK_SECONDS)) // 60))
    return ("ask", ask) if ask else (None, "")


def on_pre_tool(cwd, sid, data, pid=None, now=None):
    """(decision, text): decision is 'deny', 'ask' or None; text is the reason or context to show."""
    now = now or time.time()
    opened = walkie._open(cwd)
    if not opened or not sid or not isinstance(data, dict):
        return None, ""
    walkie._ensure(opened, sid, pid, now)
    conn = opened[0]
    ti = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    if data.get("tool_name") == "Bash":
        return _bash_check(conn, sid, ti.get("command"), cwd or os.getcwd(), now)
    path = ti.get("file_path") or ti.get("notebook_path") or ""
    if data.get("tool_name") == "Write":
        reason = _migration_block(conn, sid, path if os.path.isabs(path) else os.path.join(cwd or "", path), now)
        if reason:
            return "deny", reason
    return None, walkie.on_pre_edit(cwd, sid, path, pid, now)
