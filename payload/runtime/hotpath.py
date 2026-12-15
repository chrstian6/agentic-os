"""Hot paths: code where a deferred shortcut costs money, data or trust.

A `ponytail:` marker is fine on a button. On a bid, payment, ledger, auth or realtime
path it is a known defect waiting for volume. This module finds the hot files in a
diff, the markers newly added to them, and whether the diff adds a concurrency test.
"""
import os
import re
import subprocess

from . import paths, util

# Matched as whole words of the path, after camelCase is split: `placeBid.ts` -> place bid ts.
DEFAULT = [
    "bid", "bids", "bidding", "bidder", "bidders", "auction", "auctions", "proxy_bid",
    "payment", "payments", "payout", "payouts", "ledger", "ledgers", "invoice", "invoices",
    "wallet", "wallets", "balance", "balances", "checkout", "refund", "refunds", "settle",
    "settlement", "settlements", "escrow", "stripe", "billing", "charge", "charges",
    "auth", "session", "sessions", "login", "realtime", "socket", "websocket",
]

MARKER = re.compile(r"\bponytail:")
TEST_FILE = re.compile(r"(^|/)(tests?|__tests__|spec|e2e)/|\.(test|spec)\.[a-z]+$|(^|/)test_[^/]*\.py$")
CONCURRENCY = re.compile(
    r"concurren|\brace\b|promise\.all|in parallel|simultaneous|at once|for update|"
    r"asyncio\.gather|threading|same time|double.?(submit|click|spend)|idempoten",
    re.I)
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def patterns(config_path="default"):
    """Default words plus a project's `extra` list from config/hotpath.json."""
    if config_path == "default":
        config_path = paths.config("hotpath.json")
    words = list(DEFAULT)
    if config_path:
        cfg = util.load_json(config_path, {}) or {}
        words += [w.lower() for w in cfg.get("extra", [])]
    return words


def _words(path):
    split = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", path)
    return set(re.split(r"[^a-z0-9_]+", split.lower())) | set(re.split(r"[^a-z0-9]+", split.lower()))


# Words too common in prose to mark a task hot ("this session", "balance the layout").
PROSE_NOISE = {"session", "sessions", "balance", "balances", "charge", "charges", "socket", "login"}


def task_is_hot(text, words=None):
    """True when a task's wording names a hot path."""
    if words is None:
        words = patterns()
    return bool(_words(text or "") & (set(words) - PROSE_NOISE))


def is_test(path):
    return bool(TEST_FILE.search(path))


# Not code that runs: docs, agent config, styles.
INERT = re.compile(r"(^|/)\.claude/|\.(md|mdx|txt|css|scss|svg|png|jpe?g|webp)$", re.I)


def is_hot(path, words=None):
    if words is None:
        words = patterns()
    if INERT.search(path):
        return False
    # A Next.js route group like `(bidder)` names an audience, not a hot write.
    path = re.sub(r"\([^/]*\)/", "", path)
    return bool(_words(path) & set(words))


def _parse(diff):
    """Yield (file, new_line_number_or_None, added_text) for each changed line."""
    current, line = None, 0
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            target = raw[4:].strip()
            current = None if target == "/dev/null" else re.sub(r"^b/", "", target)
            continue
        if raw.startswith("--- ") or raw.startswith("diff --git"):
            continue
        m = HUNK.match(raw)
        if m:
            line = int(m.group(1))
            continue
        if current is None:
            continue
        if raw.startswith("+"):
            yield current, line, raw[1:]
            line += 1
        elif raw.startswith("-"):
            yield current, None, None
        elif raw.startswith(" "):
            line += 1


def analyze(diff, untracked=None, words=None):
    """Report hot files, new markers on them, and whether a concurrency test was added."""
    if words is None:
        words = patterns()
    changed, markers, other, conc = [], [], [], False

    def see(f, n, text):
        nonlocal conc
        if f not in changed:
            changed.append(f)
        if text is None:
            return
        if is_test(f):
            conc = conc or bool(CONCURRENCY.search(text))
        elif MARKER.search(text):
            m = {"file": f, "line": n, "text": text.strip()[:200]}
            (markers if is_hot(f, words) else other).append(m)

    for f, n, text in _parse(diff or ""):
        see(f, n, text)
    for f, body in (untracked or {}).items():
        for i, text in enumerate(body.splitlines(), 1):
            see(f, i, text)
    hot = [f for f in changed if is_hot(f, words) and not is_test(f)]
    return {"hot_files": hot, "hot_markers": markers, "other_markers": other,
            "concurrency_test": conc}


def _git(cwd, *args):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def collect(cwd=None):
    """The diff of this branch's work (committed and not) against the base, or None outside git."""
    top = _git(cwd or os.getcwd(), "rev-parse", "--show-toplevel")
    if top is None:
        return None
    cwd = top.strip()
    base = "HEAD"
    for ref in ("origin/main", "main", "origin/master", "master"):
        mb = _git(cwd, "merge-base", "HEAD", ref)
        if mb:
            base = mb.strip()
            break
    diff = _git(cwd, "diff", base) or ""
    untracked = {}
    for f in (_git(cwd, "ls-files", "--others", "--exclude-standard") or "").splitlines():
        full = os.path.join(cwd, f)
        try:
            if os.path.getsize(full) > 1_000_000:
                continue
            with open(full, encoding="utf-8") as fh:
                untracked[f] = fh.read()
        except (OSError, UnicodeDecodeError):
            continue
    return analyze(diff, untracked)


def warnings(hot):
    """A new marker off the hot path: not a failure, but a limit that belongs in the task list."""
    return ["new ponytail: marker at %s:%s - record the limit as a tradeoffs line and a task, "
            "not a code comment" % (m["file"], m["line"]) for m in (hot or {}).get("other_markers", [])]


def findings(hot, evidence_blob, allow_hot_markers=False):
    """Audit findings for a hot diff: markers, a missing concurrency test, a missing scale review."""
    if not hot or not hot.get("hot_files"):
        return []
    out = []
    if not allow_hot_markers:
        for m in hot["hot_markers"]:
            out.append("new ponytail: marker on a hot path at %s:%s - hot paths take no deferred "
                       "shortcuts; build it properly, or rerun with --allow-hot-markers once the "
                       "owner approves" % (m["file"], m["line"]))
    if not hot["concurrency_test"]:
        out.append("hot path changed (%s) but the diff adds no concurrency test"
                   % ", ".join(hot["hot_files"][:3]))
    if "scale:" not in evidence_blob and "scale-review" not in evidence_blob:
        out.append("hot path changed but no scale-review recorded (a reviewer `scale:` line)")
    return out
