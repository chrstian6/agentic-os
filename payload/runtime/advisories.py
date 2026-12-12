"""`aos advisories`: new security advisories that hit this project's npm lockfile.

The app team's realistic "zero-day" watch: every run asks the GitHub Advisory Database for
reviewed npm advisories modified since the last successful run, matches them against the
exact versions in package-lock.json, and marks any whose CVE is on CISA's Known Exploited
Vulnerabilities list. A run that cannot reach a feed is an error and does not move the
watermark, so the next run covers the same window again.
"""
import datetime
import json
import os
import re
import urllib.request

from . import paths, util

GITHUB = "https://api.github.com/advisories"
KEV = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
SEVERITIES = ["unknown", "low", "medium", "high", "critical"]
MAX_PAGES = 30
FIRST_RUN_DAYS = 30


class FeedError(RuntimeError):
    pass


def _fetch(url, headers):
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, dict(r.headers), r.read().decode("utf-8")
    except Exception as exc:  # network, TLS, HTTP errors: all mean "no answer"
        raise FeedError("%s: %s" % (url.split("?")[0], exc))


# --- the lockfile ---

def lock_packages(root):
    """{name: set(versions)} from package-lock.json (lockfile v1, v2 or v3)."""
    path = os.path.join(root, "package-lock.json")
    try:
        with open(path) as fh:
            data = json.load(fh)
    except (IOError, OSError, ValueError) as exc:
        raise FeedError("cannot read %s: %s" % (path, exc))
    out = {}
    pkgs = data.get("packages")
    if isinstance(pkgs, dict):
        for key, meta in pkgs.items():
            if not key or "node_modules/" not in key or not isinstance(meta, dict) or meta.get("link"):
                continue
            # An alias (node_modules/fast-glob -> tinyglobby) installs meta.name, not the folder name.
            name = meta.get("name") or key.rsplit("node_modules/", 1)[1]
            if meta.get("version"):
                out.setdefault(name, set()).add(meta["version"])
        return out

    def walk(deps):
        for name, meta in (deps or {}).items():
            if isinstance(meta, dict) and meta.get("version"):
                out.setdefault(name, set()).add(meta["version"])
                walk(meta.get("dependencies"))
    walk(data.get("dependencies"))
    return out


# --- version ranges (GitHub's "vulnerable_version_range": ">= 1.0.0, < 1.2.3") ---

_VER = re.compile(r"^v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:-([0-9A-Za-z.-]+))?(?:\+.*)?$")


def _parse(v):
    m = _VER.match(v.strip())
    if not m:
        return None
    nums = tuple(int(x or 0) for x in m.group(1, 2, 3))
    pre = m.group(4)
    # A release sorts after its pre-releases: (nums, 1, ()) > (nums, 0, pre parts).
    parts = tuple((0, int(p)) if p.isdigit() else (1, p) for p in pre.split(".")) if pre else ()
    return nums, 0 if pre else 1, parts


def in_range(version, rng):
    """True when `version` satisfies every comparator in `rng`. Unparseable means True:
    an advisory we cannot rule out is reported, not dropped."""
    v = _parse(version)
    if v is None or not rng:
        return True
    for clause in rng.split(","):
        clause = clause.strip()
        m = re.match(r"^(<=|>=|<|>|=)?\s*(.+)$", clause)
        if not m:
            return True
        op, target = m.group(1) or "=", _parse(m.group(2))
        if target is None:
            return True
        ok = {"<": v < target, "<=": v <= target, ">": v > target, ">=": v >= target, "=": v == target}[op]
        if not ok:
            return False
    return True


# --- feeds ---

def _next_link(headers):
    link = headers.get("Link") or headers.get("link") or ""
    m = re.search(r'<([^>]+)>;\s*rel="next"', link)
    return m.group(1) if m else None


def github_advisories(since, token=None, fetch=_fetch):
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "agentic-os"}
    if token:
        headers["Authorization"] = "Bearer " + token
    url = "%s?ecosystem=npm&type=reviewed&per_page=100&modified=%%3E%%3D%s" % (GITHUB, since)
    out = []
    for _ in range(MAX_PAGES):
        status, hdrs, body = fetch(url, headers)
        if status != 200:
            raise FeedError("GitHub advisories returned HTTP %s" % status)
        try:
            page = json.loads(body)
        except ValueError as exc:
            raise FeedError("GitHub advisories: unreadable JSON: %s" % exc)
        if not isinstance(page, list):
            raise FeedError("GitHub advisories: expected a list, got %s" % type(page).__name__)
        out.extend(page)
        url = _next_link(hdrs)
        if not url:
            return out
    raise FeedError("GitHub advisories: more than %d pages; narrow --since" % MAX_PAGES)


def kev_cves(fetch=_fetch):
    status, _h, body = fetch(KEV, {"User-Agent": "agentic-os"})
    if status != 200:
        raise FeedError("CISA KEV returned HTTP %s" % status)
    try:
        data = json.loads(body)
        cves = {v["cveID"] for v in data["vulnerabilities"]}
    except (ValueError, KeyError, TypeError) as exc:
        raise FeedError("CISA KEV feed shape changed (expected vulnerabilities[].cveID): %s" % exc)
    if not cves:
        raise FeedError("CISA KEV feed is empty")
    return cves


def match(advisories, packages, kev=frozenset()):
    hits = []
    for adv in advisories:
        for vuln in adv.get("vulnerabilities") or []:
            pkg = vuln.get("package") or {}
            if (pkg.get("ecosystem") or "npm").lower() != "npm" or pkg.get("name") not in packages:
                continue
            bad = sorted(v for v in packages[pkg["name"]] if in_range(v, vuln.get("vulnerable_version_range")))
            if not bad:
                continue
            cve = adv.get("cve_id")
            hits.append({"ghsa": adv.get("ghsa_id"), "cve": cve, "kev": bool(cve and cve in kev),
                         "severity": (adv.get("severity") or "unknown").lower(), "package": pkg["name"],
                         "installed": bad, "range": vuln.get("vulnerable_version_range"),
                         "patched": vuln.get("first_patched_version"), "summary": adv.get("summary", "")})
    return hits


def check(root, since=None, token=None, fetch=_fetch, today=None):
    from .scan import state_file
    state_path = state_file(root, "advisories.json")
    st = util.load_json(state_path, {}) or {}
    if not isinstance(st, dict):
        st = {}
    # GitHub filters `modified` by UTC date; re-read one day back so no edge of a day is lost.
    today = today or datetime.datetime.now(datetime.timezone.utc).date()
    if not since and st.get("last_run"):
        try:
            since = (datetime.date.fromisoformat(str(st["last_run"])) - datetime.timedelta(days=1)).isoformat()
        except ValueError:
            since = None  # corrupt state: fall back to the first-run window
    st["seen"] = [x for x in st.get("seen") or [] if isinstance(x, str)] if isinstance(st.get("seen"), list) else []
    since = since or (today - datetime.timedelta(days=FIRST_RUN_DAYS)).isoformat()
    packages = lock_packages(root)
    advs, kev = github_advisories(since, token, fetch), kev_cves(fetch)
    try:
        hits = match(advs, packages, kev)
    except (AttributeError, TypeError, KeyError) as exc:
        raise FeedError("GitHub advisories: unexpected shape: %s: %s" % (type(exc).__name__, exc))
    seen = set(st.get("seen", []))
    for h in hits:
        # A new installed version or a fresh KEV listing makes an old advisory new again.
        h["key"] = "%s|%s|%s|%s" % (h["ghsa"], h["package"], ",".join(h["installed"]), "kev" if h["kev"] else "")
        h["new"] = h["key"] not in seen
    # Only a run that reached both feeds moves the watermark (errors raise before this line).
    st = {"last_run": today.isoformat(), "seen": sorted(seen | {h["key"] for h in hits})}
    util.save_json(state_path, st)
    return {"since": since, "packages": len(packages), "hits": hits,
            "new": [h for h in hits if h["new"]], "checked_at": util.now()}


def exit_code(res, fail_on="medium"):
    floor = SEVERITIES.index(fail_on)
    return 1 if any(h["kev"] or SEVERITIES.index(h["severity"] if h["severity"] in SEVERITIES else "unknown") >= floor
                    for h in res["new"]) else 0
