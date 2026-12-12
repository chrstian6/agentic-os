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
