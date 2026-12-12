"""`aos scan`: run the installed security scanners and normalise what they find.

Deterministic checks the model cannot talk its way around: known CVEs in dependencies
(npm audit, osv-scanner), committed secrets (gitleaks), static patterns (semgrep). A missing
scanner is reported as skipped, never silently passed over, and a scanner that fails is an
error, not a clean result. Secret values are never stored: only the rule, file and line.
"""
import json
import os
import shutil
import subprocess
import tempfile

from . import paths, util

SEVERITIES = ["unknown", "info", "low", "medium", "high", "critical"]
LOCKFILES = ["package-lock.json", "pnpm-lock.yaml", "yarn.lock", "requirements.txt", "poetry.lock",
             "Pipfile.lock", "go.sum", "Cargo.lock", "Gemfile.lock", "composer.lock"]
INSTALL = {
    "npm-audit": "ships with npm",
    "osv-scanner": "brew install osv-scanner",
    "gitleaks": "brew install gitleaks",
    "semgrep": "brew install semgrep",
}
TIMEOUT = 900


def _run(cmd, cwd, env=None):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT,
                           env=dict(os.environ, **(env or {})))
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "timed out after %ss" % TIMEOUT
    except OSError as exc:
        return 127, "", str(exc)


def _sev(value):
    v = str(value or "").lower()
    v = {"moderate": "medium", "error": "high", "warning": "medium", "note": "low"}.get(v, v)
    return v if v in SEVERITIES else "unknown"


def _cvss_sev(score):
    try:
        s = float(score)
    except (TypeError, ValueError):
        return "unknown"
    return "critical" if s >= 9 else "high" if s >= 7 else "medium" if s >= 4 else "low" if s > 0 else "info"


def _finding(tool, ident, severity, where, summary, key=None):
    return {"tool": tool, "id": ident, "severity": severity, "where": where, "summary": summary,
            "key": key or "%s|%s|%s" % (tool, ident, where)}


class ParseError(ValueError):
    pass


def _json(text):
    try:
        return json.loads(text)
    except ValueError as exc:
        raise ParseError("output is not JSON: %s" % exc)


# --- parsers: one per tool, each raises ParseError on a shape it does not know ---

def parse_npm_audit(stdout):
    data = _json(stdout)
    if not isinstance(data, dict) or "error" in data:
        raise ParseError("npm audit reported an error: %s" % (data.get("error") if isinstance(data, dict) else data))
    vulns = data.get("vulnerabilities")
    if not isinstance(vulns, dict):
        raise ParseError("npm audit JSON has no 'vulnerabilities' map (npm 7+ format expected)")
    out = []
    for name, v in vulns.items():
        via = [x for x in v.get("via", []) if isinstance(x, dict)]
        ids = sorted({str(x.get("url") or x.get("source") or x.get("title")) for x in via}) or ["via " + ", ".join(
            str(x) for x in v.get("via", []))]
        title = via[0].get("title") if via else "vulnerable through a dependency"
        fix = v.get("fixAvailable")
        hint = "fix available" if fix else "no fix available"
        out.append(_finding("npm-audit", ids[0], _sev(v.get("severity")), "%s@%s" % (name, v.get("range", "?")),
                            "%s (%s)" % (title, hint)))
    return out


def parse_osv(stdout):
    data = _json(stdout)
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise ParseError("osv-scanner JSON has no 'results' list")
    out = []
    for res in data.get("results", []):
        for pkg in res.get("packages", []):
            p = pkg.get("package", {})
            sev_by_id = {}
            for g in pkg.get("groups", []):
                for i in g.get("ids", []):
                    sev_by_id[i] = _cvss_sev(g.get("max_severity"))
            for v in pkg.get("vulnerabilities", []):
                vid = v.get("id", "?")
                where = "%s@%s (%s)" % (p.get("name", "?"), p.get("version", "?"), p.get("ecosystem", "?"))
                out.append(_finding("osv-scanner", vid, sev_by_id.get(vid, "unknown"), where,
                                    v.get("summary") or ", ".join(v.get("aliases", [])) or vid))
    return out


def parse_gitleaks(report_text):
    data = _json(report_text or "[]")
    if not isinstance(data, list):
        raise ParseError("gitleaks report is not a JSON list")
    out = []
    for f in data:
        rule = f.get("RuleID", "?")
        where = "%s:%s" % (f.get("File", "?"), f.get("StartLine", "?"))
        if f.get("Commit"):
            where += " @%s" % str(f["Commit"])[:12]
        # The secret itself (Secret, Match) is deliberately dropped: an artifact is not a vault.
        out.append(_finding("gitleaks", rule, "high", where, "possible secret (%s); rotate it if real" % rule,
                            key="gitleaks|%s" % (f.get("Fingerprint") or where + rule)))
    return out


def parse_semgrep(stdout):
    data = _json(stdout)
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise ParseError("semgrep JSON has no 'results' list")
    out = []
    for r in data["results"]:
        extra = r.get("extra", {})
        where = "%s:%s" % (r.get("path", "?"), r.get("start", {}).get("line", "?"))
        out.append(_finding("semgrep", r.get("check_id", "?"), _sev(extra.get("severity")), where,
                            (extra.get("message") or "").strip().splitlines()[0][:200] if extra.get("message") else ""))
    return out


# --- the run ---

def _lockfiles(root):
    return [f for f in LOCKFILES if os.path.isfile(os.path.join(root, f))]


def _tool_npm(root, run, which):
    if not os.path.isfile(os.path.join(root, "package-lock.json")):
        return None, "no package-lock.json"
    if not which("npm"):
        return None, "npm not installed"
    code, out, err = run(["npm", "audit", "--json"], root)
    if code not in (0, 1):
        return ("error", "exit %s: %s" % (code, (err or out)[-300:])), None
    return ("ok", parse_npm_audit(out)), None


def _tool_osv(root, run, which):
    locks = _lockfiles(root)
    if not locks:
        return None, "no lockfile"
    if not which("osv-scanner"):
        return None, "osv-scanner not installed (%s)" % INSTALL["osv-scanner"]
    cmd = ["osv-scanner", "scan", "--format", "json"]
    for lf in locks:
        cmd += ["-L", lf]
    code, out, err = run(cmd, root)
    if code not in (0, 1):  # 0 clean, 1 vulnerabilities; 127/128 and others are errors
        return ("error", "exit %s: %s" % (code, (err or out)[-300:])), None
    return ("ok", parse_osv(out)), None


def _tool_gitleaks(root, run, which):
    if not which("gitleaks"):
        return None, "gitleaks not installed (%s)" % INSTALL["gitleaks"]
    fd, report = tempfile.mkstemp(prefix="aos-gitleaks-", suffix=".json")
    os.close(fd)
    try:
        mode = ["git", root] if os.path.isdir(os.path.join(root, ".git")) or os.path.isfile(
            os.path.join(root, ".git")) else ["dir", root]
        code, out, err = run(["gitleaks"] + mode + ["--redact", "--no-banner", "--report-format", "json",
                                                     "--report-path", report], root)
        # Exit 1 means leaks OR an error, so the report decides: no readable report is an error.
        with open(report) as fh:
            text = fh.read()
        if code not in (0, 1) or (code == 1 and not text.strip()):
            return ("error", "exit %s: %s" % (code, (err or out)[-300:])), None
        return ("ok", parse_gitleaks(text)), None
    finally:
        os.unlink(report)


def _tool_semgrep(root, run, which):
    if not which("semgrep"):
        return None, "semgrep not installed (%s)" % INSTALL["semgrep"]
    code, out, err = run(["semgrep", "scan", "--config", "p/default", "--json", "--metrics", "off", "--quiet", "."],
                         root, {"SEMGREP_SEND_METRICS": "off"})
    if code not in (0, 1):  # 0 ran (findings or not), 1 findings with --error; 2+ failed
        return ("error", "exit %s: %s" % (code, (err or out)[-300:])), None
    return ("ok", parse_semgrep(out)), None


TOOLS = [("npm-audit", _tool_npm), ("osv-scanner", _tool_osv), ("gitleaks", _tool_gitleaks), ("semgrep", _tool_semgrep)]


def scan(root, only=None, run=_run, which=shutil.which):
    res = {"root": root, "ran": [], "skipped": [], "errors": [], "findings": []}
    for name, fn in TOOLS:
        if only and name not in only:
            continue
        try:
            outcome, skipped = fn(root, run, which)
        except (ParseError, AttributeError, TypeError, KeyError, IndexError) as exc:
            outcome, skipped = ("error", "unreadable output: %s: %s" % (type(exc).__name__, exc)), None
        if skipped:
            res["skipped"].append({"tool": name, "reason": skipped})
        elif outcome[0] == "error":
            res["errors"].append({"tool": name, "detail": outcome[1]})
        else:
            res["ran"].append(name)
            res["findings"].extend(outcome[1])
    res["counts"] = {s: sum(1 for f in res["findings"] if f["severity"] == s) for s in SEVERITIES}
    return res


def compare(res, previous):
    """Mark what is new since the last scan. Only tools that ran in both can say 'fixed'."""
    prev = {f["key"]: f for f in (previous or {}).get("findings", [])}
    keys = {f["key"] for f in res["findings"]}
    both = set(res["ran"]) & set((previous or {}).get("ran", []))
    res["new"] = [f for f in res["findings"] if f["key"] not in prev]
    res["fixed"] = sorted(k for k, f in prev.items() if k not in keys and f["tool"] in both)
    res["first_run"] = previous is None
    return res


def exit_code(res, fail_on="high", new_only=False, require=()):
    if res["errors"]:
        return 3
    if set(require) & {s["tool"] for s in res["skipped"]} or not res["ran"]:
        return 2
    floor = SEVERITIES.index(fail_on)
    pool = res["new"] if new_only else res["findings"]
    return 1 if any(SEVERITIES.index(f["severity"]) >= floor for f in pool) else 0


def state_file(root, name):
    """One baseline per scanned project, so a global install does not mix projects."""
    import hashlib
    key = hashlib.sha1(os.path.realpath(root).encode()).hexdigest()[:12]
    return paths.state("security", key, name)


def run_and_record(root, only=None, run=_run, which=shutil.which):
    latest = state_file(root, "scan-latest.json")
    previous = util.load_json(latest, {}) or None  # missing or corrupt: no baseline, so everything is new
    res = compare(scan(root, only, run, which), previous)
    res["scanned_at"] = util.now()
    if not res["errors"]:
        # A failed scan must not become the baseline, or its gaps would read as "fixed" next time.
        if previous is not None:
            util.save_json(state_file(root, "scan-previous.json"), previous)
        # A partial run (--tools) keeps the other tools' last findings, so the next full run
        # does not report them all as new.
        kept = [f for f in (previous or {}).get("findings", []) if f["tool"] not in res["ran"]]
        ran = sorted(set(res["ran"]) | set((previous or {}).get("ran", [])))
        util.save_json(latest, {"root": root, "ran": ran, "findings": res["findings"] + kept,
                                "scanned_at": res["scanned_at"]})
    return res
