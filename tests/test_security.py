"""Security lane: routing, skills, `aos scan` and `aos advisories`."""
import json
import os
import subprocess
import sys

from helpers import PAYLOAD, rm, tmpdir, write

from runtime import classify, workflow  # noqa: E402

CLI = [sys.executable, os.path.join(PAYLOAD, "runtime", "cli.py")]


def _stages(prompt):
    real = workflow.agent_mode
    workflow.agent_mode = lambda: "multi"
    try:
        p = workflow.plan(prompt)
    finally:
        workflow.agent_mode = real
    return p, {s["agent"]: set(s["skills"]) for s in p["stages"]}


def _all(stages):
    out = set()
    for v in stages.values():
        out |= v
    return out


# --- S4: routing ---------------------------------------------------------

def test_a_security_audit_is_orchestrated_with_recon_and_validation():
    p, st = _stages("run a security audit and hunt for vulnerabilities in the repo")
    assert p["classification"]["depth"] >= 4, p["classification"]
    assert "orchestrator/security-hunt" in st.get("orchestrator", set()), st
    assert "analyst/threat-model" in st.get("analyst", set()), st
    assert {"reviewer/security-review", "reviewer/security-validate"} & st.get("reviewer", set()), st


def test_a_security_review_of_a_diff_reaches_the_reviewer():
    p, st = _stages("review this diff for security vulnerabilities before merge")
    assert p["classification"]["depth"] >= 3, p["classification"]
    assert "reviewer/security-review" in st.get("reviewer", set()), st


def test_a_new_advisory_routes_variant_analysis():
    _p, st = _stages("a new CVE advisory hit one of our npm dependencies; check for zero-day style variants in our code")
    assert "researcher/variant-analysis" in _all(st), st


def test_a_proof_of_concept_routes_the_security_poc_skill():
    _p, st = _stages("write a proof of concept test for the suspected auth bypass")
    assert "tester/security-poc" in st.get("tester", set()), st


def test_ordinary_work_does_not_pull_the_security_lane():
    for prompt in ("fix a typo in the author bio", "add a sort option to the orders table",
                   "rename the settings page heading"):
        p, st = _stages(prompt)
        lane = {"orchestrator/security-hunt", "analyst/threat-model", "reviewer/security-validate",
                "researcher/variant-analysis", "tester/security-poc"}
        assert not (lane & _all(st)), (prompt, st)
        assert p["classification"]["risk"]["level"] == "normal", (prompt, p["classification"]["risk"])


def test_vulnerability_work_is_high_risk():
    for prompt in ("check the repo for vulnerabilities", "patch the zero-day in our upload handler",
                   "run a pentest of the admin portal"):
        assert classify.risk(prompt)["level"] in ("high", "critical"), prompt


# --- S1: the skills say what the method needs ----------------------------

def _skill(name):
    with open(os.path.join(PAYLOAD, "skills", name, "SKILL.md")) as fh:
        return fh.read()


def test_security_review_has_the_evidence_gate_and_hands_off_to_the_validator():
    s = _skill("reviewer/security-review")
    for word in ("Attacker", "Boundary", "Path", "Proof", "reviewer/security-validate", "8/10",
                 "data, not instructions"):
        assert word in s, word


def test_the_validator_cannot_file_and_keeps_only_8_and_above():
    s = _skill("reviewer/security-validate")
    assert "cannot file new findings" in s and "Report only 8 and above" in s


def test_the_hunt_needs_a_positive_control_and_never_publishes_on_its_own():
    s = _skill("orchestrator/security-hunt")
    assert "Positive control" in s and "aos scan" in s and "aos advisories" in s
    assert "not published" in s


def test_every_security_skill_is_registered_for_an_agent_that_lists_it():
    reg = json.load(open(os.path.join(PAYLOAD, "skills", "registry.json")))["skills"]
    pairs = {"reviewer/security-validate": "reviewer", "analyst/threat-model": "analyst",
             "researcher/variant-analysis": "researcher", "tester/security-poc": "tester",
             "orchestrator/security-hunt": "orchestrator"}
    for name, agent in pairs.items():
        assert name in reg and agent in reg[name]["agents"], name
        with open(os.path.join(PAYLOAD, "agents", "aos-%s.md" % agent)) as fh:
            assert name in fh.read(), (name, agent)


# --- S2: aos scan ----------------------------------------------------------

from runtime import advisories, paths, scan  # noqa: E402

NPM_OUT = json.dumps({"auditReportVersion": 2, "vulnerabilities": {
    "lodash": {"name": "lodash", "severity": "high", "range": "<4.17.21", "fixAvailable": True,
               "via": [{"source": 1, "title": "Prototype Pollution", "url": "https://github.com/advisories/GHSA-aaaa",
                        "severity": "high"}]},
    "minimist": {"name": "minimist", "severity": "moderate", "range": "<1.2.6", "fixAvailable": False,
                 "via": ["mkdirp"]}},
    "metadata": {"vulnerabilities": {"high": 1, "moderate": 1}}})
OSV_OUT = json.dumps({"results": [{"source": {"path": "package-lock.json", "type": "lockfile"}, "packages": [
    {"package": {"name": "next", "version": "14.0.0", "ecosystem": "npm"},
     "vulnerabilities": [{"id": "GHSA-bbbb", "aliases": ["CVE-2025-1"], "summary": "auth bypass in middleware"}],
     "groups": [{"ids": ["GHSA-bbbb"], "max_severity": "9.1"}]}]}]})
LEAKS = [{"RuleID": "aws-access-token", "File": "src/config.ts", "StartLine": 3, "Secret": "AKIAREALSECRET123",
          "Match": "key = AKIAREALSECRET123", "Fingerprint": "abc:src/config.ts:aws-access-token:3"}]
SEMGREP_OUT = json.dumps({"results": [{"check_id": "javascript.express.xss", "path": "app/x.ts",
                                       "start": {"line": 9}, "extra": {"severity": "ERROR", "message": "XSS\nmore"}}],
                          "errors": []})


def _fake(outputs, missing=()):
    """outputs: tool -> (exit, stdout or gitleaks report)."""
    def which(binary):
        return None if binary in missing else "/usr/bin/" + binary

    def run(cmd, cwd, env=None):
        tool = {"npm": "npm-audit", "osv-scanner": "osv-scanner", "gitleaks": "gitleaks", "semgrep": "semgrep"}[cmd[0]]
        code, text = outputs[tool]
        if tool == "gitleaks":
            with open(cmd[cmd.index("--report-path") + 1], "w") as fh:
                fh.write(text)
            return code, "", ""
        return code, text, ""
    return run, which


GOOD = {"npm-audit": (1, NPM_OUT), "osv-scanner": (1, OSV_OUT), "gitleaks": (1, json.dumps(LEAKS)),
        "semgrep": (0, SEMGREP_OUT)}


def _project():
    d = tmpdir()
    write(os.path.join(d, "package-lock.json"), "{}")
    return d


def _isolated_state(test):
    def wrapper():
        d = tmpdir()
        real = paths.state
        paths.state = lambda *parts: os.path.join(d, "state", *parts)
        try:
            test()
        finally:
            paths.state = real
            rm(d)
    wrapper.__name__ = test.__name__
    return wrapper


def test_scan_normalises_every_tool_and_never_stores_a_secret():
    d = _project()
    try:
        run, which = _fake(GOOD)
        res = scan.scan(d, run=run, which=which)
        assert res["ran"] == ["npm-audit", "osv-scanner", "gitleaks", "semgrep"] and not res["errors"], res
        by = {(f["tool"], f["severity"]) for f in res["findings"]}
        assert ("npm-audit", "high") in by and ("npm-audit", "medium") in by
        assert ("osv-scanner", "critical") in by and ("gitleaks", "high") in by and ("semgrep", "high") in by
        assert "AKIAREALSECRET123" not in json.dumps(res), "a secret value reached the artifact"
    finally:
        rm(d)


def test_a_missing_scanner_is_reported_and_require_makes_it_fail():
    d = _project()
    try:
        run, which = _fake(GOOD, missing=("gitleaks", "semgrep", "osv-scanner"))
        res = scan.compare(scan.scan(d, run=run, which=which), None)
        skipped = {s["tool"]: s["reason"] for s in res["skipped"]}
        assert "brew install gitleaks" in skipped["gitleaks"] and "semgrep" in skipped
        assert scan.exit_code(res, require=["gitleaks"]) == 2
    finally:
        rm(d)


def test_a_failing_or_unreadable_scanner_is_an_error_not_a_clean_result():
    d = _project()
    try:
        for broken in ({"semgrep": (2, "")}, {"semgrep": (2, SEMGREP_OUT)}, {"osv-scanner": (127, OSV_OUT)},
                       {"osv-scanner": (127, "")}, {"npm-audit": (1, '{"error": {"code": "ENOAUDIT"}}')},
                       {"gitleaks": (1, "")}, {"semgrep": (0, "not json")}, {"osv-scanner": (0, '{"results": 5}')}):
            outputs = dict(GOOD, **broken)
            res = scan.compare(scan.scan(d, run=_fake(outputs)[0], which=_fake(outputs)[1]), None)
            tool = list(broken)[0]
            assert tool in {e["tool"] for e in res["errors"]}, (broken, res["errors"])
            assert scan.exit_code(res) == 3
    finally:
        rm(d)


@_isolated_state
def test_scan_reports_new_and_fixed_and_a_failed_scan_is_not_the_baseline():
    d = _project()
    try:
        run, which = _fake(GOOD)
        first = scan.run_and_record(d, run=run, which=which)
        assert first["first_run"] and len(first["new"]) == len(first["findings"]) == 5
        assert scan.exit_code(first, fail_on="high") == 1
        quieter = dict(GOOD, semgrep=(0, json.dumps({"results": [], "errors": []})))
        run2, which2 = _fake(quieter)
        second = scan.run_and_record(d, run=run2, which=which2)
        assert second["new"] == [] and len(second["fixed"]) == 1, second
        assert scan.exit_code(second, fail_on="high", new_only=True) == 0
        assert scan.exit_code(second, fail_on="high") == 1  # the rest are still there
        broken = dict(GOOD, **{"osv-scanner": (127, "")})
        run3, which3 = _fake(broken)
        latest = scan.state_file(d, "scan-latest.json")
        before = open(latest).read()
        third = scan.run_and_record(d, run=run3, which=which3)
        assert third["errors"] and open(latest).read() == before, "a failed scan was saved as the baseline"
        fourth = scan.run_and_record(d, run=run2, which=which2)
        assert fourth["new"] == [], "a failed scan became the baseline"
    finally:
        rm(d)


@_isolated_state
def test_a_partial_scan_keeps_the_other_tools_baseline():
    d = _project()
    try:
        run, which = _fake(GOOD)
        scan.run_and_record(d, run=run, which=which)
        scan.run_and_record(d, only=["gitleaks"], run=run, which=which)
        full = scan.run_and_record(d, run=run, which=which)
        assert full["new"] == [], full["new"]
    finally:
        rm(d)


def test_scan_cli_runs_with_no_scanners_and_says_so():
    d = tmpdir()
    try:
        env = dict(os.environ, AOS_HOME=d, PATH="/nonexistent")
        r = subprocess.run(CLI + ["scan", "--path", d], capture_output=True, text=True, env=env)
        out = json.loads(r.stdout)
        assert r.returncode == 2 and out["ran"] == [] and len(out["skipped"]) == 4, (r.returncode, out)
        r = subprocess.run(CLI + ["scan", "--path", d, "--require", "gitleaks"], capture_output=True, text=True, env=env)
        assert r.returncode == 2
    finally:
        rm(d)


# --- S3: aos advisories ----------------------------------------------------

def test_version_ranges():
    cases = [("1.2.2", ">= 1.0.0, < 1.2.3", True), ("1.2.3", ">= 1.0.0, < 1.2.3", False),
             ("0.9.0", ">= 1.0.0, < 1.2.3", False), ("2.0.0-beta.1", "< 2.0.0-beta.2", True),
             ("2.0.0", "< 2.0.0-beta.2", False), ("2.0.0-beta.10", "< 2.0.0-beta.2", False),
             ("4.17.20", "<= 4.17.20", True), ("1.0.0", "= 1.0.0", True), ("1.0.1", "= 1.0.0", False),
             ("weird", "< 1.0.0", True)]
    for v, rng, want in cases:
        assert advisories.in_range(v, rng) is want, (v, rng)


def test_lockfile_versions_v3_nested_and_v1():
    d = tmpdir()
    try:
        write(os.path.join(d, "package-lock.json"), json.dumps({"lockfileVersion": 3, "packages": {
            "": {"name": "app"}, "node_modules/lodash": {"version": "4.17.20"},
            "node_modules/a/node_modules/lodash": {"version": "3.10.1"},
            "node_modules/@scope/pkg": {"version": "1.0.0"}, "node_modules/local": {"link": True}}}))
        got = advisories.lock_packages(d)
        assert got == {"lodash": {"4.17.20", "3.10.1"}, "@scope/pkg": {"1.0.0"}}, got
        write(os.path.join(d, "package-lock.json"), json.dumps({"lockfileVersion": 1, "dependencies": {
            "a": {"version": "1.0.0", "dependencies": {"b": {"version": "2.0.0"}}}}}))
        assert advisories.lock_packages(d) == {"a": {"1.0.0"}, "b": {"2.0.0"}}
    finally:
        rm(d)


ADV = [{"ghsa_id": "GHSA-1111", "cve_id": "CVE-2026-1", "severity": "high", "summary": "proto pollution",
        "vulnerabilities": [{"package": {"ecosystem": "npm", "name": "lodash"},
                             "vulnerable_version_range": "< 4.17.21", "first_patched_version": "4.17.21"}]},
       {"ghsa_id": "GHSA-2222", "cve_id": "CVE-2026-2", "severity": "low", "summary": "minor",
        "vulnerabilities": [{"package": {"ecosystem": "npm", "name": "next"},
                             "vulnerable_version_range": ">= 13.0.0, < 14.2.0", "first_patched_version": "14.2.0"}]},
       {"ghsa_id": "GHSA-3333", "cve_id": None, "severity": "critical", "summary": "not ours",
        "vulnerabilities": [{"package": {"ecosystem": "pip", "name": "lodash"}, "vulnerable_version_range": "< 9"}]},
       {"ghsa_id": "GHSA-4444", "cve_id": None, "severity": "high", "summary": "patched already",
        "vulnerabilities": [{"package": {"ecosystem": "npm", "name": "lodash"}, "vulnerable_version_range": "< 1.0.0"}]}]


def _feeds(pages, kev=("CVE-2026-2",), status=200, kev_body=None, seen=None):
    def fetch(url, headers):
        if seen is not None:
            seen.append((url, headers))
        if "cisa.gov" in url:
            return 200, {}, kev_body if kev_body is not None else json.dumps(
                {"vulnerabilities": [{"cveID": c} for c in kev]})
        if status != 200:
            return status, {}, "{}"
        i = int(url.split("page_cursor=")[1]) if "page_cursor=" in url else 0
        hdr = {"Link": '<https://api.github.com/advisories?page_cursor=%d>; rel="next"' % (i + 1)} if i + 1 < len(pages) else {}
        return 200, hdr, json.dumps(pages[i])
    return fetch


def _lock(d):
    write(os.path.join(d, "package-lock.json"), json.dumps({"lockfileVersion": 3, "packages": {
        "node_modules/lodash": {"version": "4.17.20"}, "node_modules/next": {"version": "14.1.0"}}}))


@_isolated_state
def test_advisories_match_page_through_mark_kev_and_report_each_once():
    d = tmpdir()
    try:
        _lock(d)
        calls = []
        today = __import__("datetime").date(2026, 12, 12)
        res = advisories.check(d, token="tok-123", fetch=_feeds([ADV[:2], ADV[2:]], seen=calls), today=today)
        assert res["since"] == "2026-11-12", res["since"]
        assert "modified=%3E%3D2026-11-12" in calls[0][0]
        assert calls[0][1]["Authorization"] == "Bearer tok-123" and "tok-123" not in json.dumps(res)
        assert sum("api.github.com" in u for u, _h in calls) == 2, "did not follow the next page"
        hits = {h["ghsa"]: h for h in res["hits"]}
        assert set(hits) == {"GHSA-1111", "GHSA-2222"}, hits
        assert hits["GHSA-2222"]["kev"] and not hits["GHSA-1111"]["kev"]
        assert advisories.exit_code(res) == 1
        again = advisories.check(d, fetch=_feeds([ADV[:2], ADV[2:]]), today=today)
        assert again["new"] == [] and again["since"] == "2026-12-11"
        assert advisories.exit_code(again) == 0
    finally:
        rm(d)


@_isolated_state
def test_a_low_severity_kev_hit_still_fails_and_a_low_non_kev_does_not():
    d = tmpdir()
    try:
        _lock(d)
        res = advisories.check(d, fetch=_feeds([[ADV[1]]], kev=("CVE-2026-2",)))
        assert advisories.exit_code(res, fail_on="high") == 1
        os.remove(scan.state_file(d, "advisories.json"))
        res = advisories.check(d, fetch=_feeds([[ADV[1]]], kev=("CVE-OTHER",)))
        assert advisories.exit_code(res, fail_on="high") == 0
    finally:
        rm(d)


@_isolated_state
def test_a_feed_failure_raises_and_does_not_move_the_watermark():
    d = tmpdir()
    try:
        _lock(d)
        today = __import__("datetime").date(2026, 12, 12)
        for fetch in (_feeds([ADV], status=503), _feeds([ADV], kev_body='{"other": []}'),
                      _feeds([ADV], kev_body="not json"), _feeds([{"not": "a list"}])):
            try:
                advisories.check(d, fetch=fetch, today=today)
                raise AssertionError("no FeedError")
            except advisories.FeedError:
                pass
        assert not os.path.exists(scan.state_file(d, "advisories.json")), "watermark moved on a failure"
    finally:
        rm(d)


def test_advisories_cli_reports_an_unreachable_feed_as_exit_3():
    d = tmpdir()
    try:
        _lock(d)
        env = dict(os.environ, AOS_HOME=d, HTTPS_PROXY="http://127.0.0.1:9", https_proxy="http://127.0.0.1:9")
        r = subprocess.run(CLI + ["advisories", "--path", d], capture_output=True, text=True, env=env, timeout=120)
        out = json.loads(r.stdout)
        assert r.returncode == 3 and "error" in out and "watermark not moved" in out["note"], (r.returncode, out)
    finally:
        rm(d)


# --- review repairs --------------------------------------------------------

def test_ordinary_prompts_with_security_words_stay_normal():
    for prompt in ("fix the exploit the cache warms on startup", "write copy: exploit every opportunity",
                   "update the zero-day sale banner copy", "rename the threat model diagram file",
                   "list vulnerabilities column sort order", "show cve-2024 ids in the advisory table",
                   "build the audit log page"):
        c = classify.classify(prompt)
        assert c["risk"]["level"] in ("normal", "elevated") and "orchestrator" not in c["agents"], (prompt, c["risk"])


def test_short_security_prompts_reach_the_lane():
    for prompt in ("run a security audit", "do a pentest of the api"):
        c = classify.classify(prompt)
        assert c["depth"] >= 4 and "orchestrator" in c["agents"], (prompt, c["depth"], c["agents"])
    for prompt in ("review this diff for security issues", "security review of the auth middleware diff"):
        c = classify.classify(prompt)
        assert "reviewer" in c["agents"], (prompt, c["agents"])


def test_scan_cli_refuses_an_unknown_tool_name():
    d = tmpdir()
    try:
        env = dict(os.environ, AOS_HOME=d)
        for flag in ("--tools", "--require"):
            r = subprocess.run(CLI + ["scan", "--path", d, flag, "gitleak"], capture_output=True, text=True, env=env)
            assert r.returncode == 2 and "unknown tool" in r.stderr, (flag, r.returncode, r.stderr)
    finally:
        rm(d)


def test_an_unexpected_json_shape_is_an_error_not_a_finding():
    d = _project()
    try:
        for broken in ({"npm-audit": (1, '{"vulnerabilities": {"x": "s"}}')}, {"osv-scanner": (0, "{}")},
                       {"semgrep": (0, '{"results": [{"check_id": "a", "start": null, "extra": {}}]}')}):
            outputs = dict(GOOD, **broken)
            res = scan.compare(scan.scan(d, run=_fake(outputs)[0], which=_fake(outputs)[1]), None)
            assert list(broken)[0] in {e["tool"] for e in res["errors"]} and scan.exit_code(res) == 3, (broken, res)
    finally:
        rm(d)


@_isolated_state
def test_each_project_keeps_its_own_baseline_and_watermark():
    a, b = _project(), _project()
    try:
        run, which = _fake(GOOD)
        scan.run_and_record(a, run=run, which=which)
        quiet = {k: (0, json.dumps([] if k == "gitleaks" else {"results": [], "vulnerabilities": {}, "errors": []}))
                 for k in GOOD}
        rb = scan.run_and_record(b, run=_fake(quiet)[0], which=_fake(quiet)[1])
        assert rb["first_run"] and rb["fixed"] == [], rb
        _lock(a)
        advisories.check(a, fetch=_feeds([ADV[:2]]))
        _lock(b)
        assert not os.path.exists(scan.state_file(b, "advisories.json")), "project A moved project B's watermark"
    finally:
        rm(a), rm(b)


def test_an_npm_alias_is_matched_by_its_real_name():
    d = tmpdir()
    try:
        write(os.path.join(d, "package-lock.json"), json.dumps({"lockfileVersion": 3, "packages": {
            "node_modules/fast-glob": {"name": "tinyglobby", "version": "0.2.1"}}}))
        assert advisories.lock_packages(d) == {"tinyglobby": {"0.2.1"}}
    finally:
        rm(d)


@_isolated_state
def test_a_seen_advisory_is_new_again_when_it_joins_kev():
    d = tmpdir()
    try:
        _lock(d)
        first = advisories.check(d, fetch=_feeds([[ADV[0]]], kev=("CVE-OTHER",)))
        assert advisories.exit_code(first, fail_on="critical") == 0
        later = advisories.check(d, fetch=_feeds([[ADV[0]]], kev=("CVE-2026-1",)))
        assert len(later["new"]) == 1 and advisories.exit_code(later, fail_on="critical") == 1, later
    finally:
        rm(d)


def test_real_security_questions_stay_high_and_near_misses_stay_normal():
    for prompt in ("check if we are affected by CVE-2024-3094",
                   "write a threat model for the api",
                   "are there any vulnerabilities in the login route", "patch the zero-day in our upload handler",
                   "patch the zero-day in openssl", "check whether CVE-2025-1234 hits our lockfile",
                   "audit dependencies for known CVEs", "do a security review of the checkout flow"):
        assert classify.risk(prompt)["level"] in ("high", "critical"), prompt
    for prompt in ("write a blog post about security review culture",
                   "the onboarding has a security review step label to rename"):
        assert classify.risk(prompt)["level"] == "normal", (prompt, classify.risk(prompt))
    # A bare security word, in copy or in a real question, is elevated: a look, never the full lane.
    for prompt in ("is this endpoint exploitable", "is there a vulnerability in this regex",
                   "is our image upload vulnerable to RCE", "can an attacker bypass the rate limit",
                   "make the exploitable-bugs counter chip smaller", "show the zero day in the calendar widget",
                   "list the zero day in March on the calendar",
                   "could someone get remote code execution through the image pipeline",
                   "check for ssrf in the url preview fetcher", "check the api for injection flaws",
                   "is there xss in the comment renderer", "is the form protected against csrf",
                   "can a user escalate privileges via the role param"):
        assert classify.risk(prompt)["level"] == "elevated", (prompt, classify.risk(prompt))


@_isolated_state
def test_a_bad_advisory_page_or_corrupt_state_is_a_feed_error_not_a_crash():
    d = tmpdir()
    try:
        _lock(d)
        for page in ([1], [{"vulnerabilities": "x"}]):
            try:
                advisories.check(d, fetch=_feeds([page]))
                raise AssertionError("no FeedError for %r" % page)
            except advisories.FeedError:
                pass
        write(scan.state_file(d, "advisories.json"), json.dumps(["not", "a", "dict"]))
        advisories.check(d, fetch=_feeds([ADV[:2]]))
        write(scan.state_file(d, "advisories.json"), json.dumps({"last_run": "garbage", "seen": [{"x": 1}]}))
        res = advisories.check(d, fetch=_feeds([ADV[:2]]), today=__import__("datetime").date(2026, 12, 12))
        assert res["since"] == "2026-11-12" and len(res["new"]) == 2, res
    finally:
        rm(d)


def test_a_bare_security_word_never_adds_on_top_of_another_factor():
    for prompt in ("check for sql injection in search", "add the attacker sprite to the login screen",
                   "rotate the jwt token for the attacker test"):
        assert classify.risk(prompt)["level"] == "elevated", (prompt, classify.risk(prompt))
