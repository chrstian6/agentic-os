"""aos-design: builds UI-only work, on opus, by Jakob's and Hick's laws and the anti-slop gate."""
import os

from helpers import PAYLOAD

from runtime import registry, router, workflow  # noqa: E402

AGENT = os.path.join(PAYLOAD, "agents", "aos-design.md")
UI_ONLY = ("build the orders page with status filters", "redesign the checkout form")
NOT_UI = ("add an orders API endpoint and show it on the orders page",
          "redesign the checkout form and charge the card with stripe",
          "fix the retry limit in the webhook worker", "add an index on orders.created_at")


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _plan(prompt):
    real = workflow.agent_mode
    workflow.agent_mode = lambda: "multi"
    try:
        return workflow.plan(prompt)
    finally:
        workflow.agent_mode = real


def test_the_agent_is_an_opus_writer():
    meta, body = registry.parse_frontmatter(_read(AGENT))
    assert meta["name"] == "aos-design" and meta["model"] == "opus"
    assert {"Read", "Edit", "Write", "Bash"} <= set(meta["tools"])


def test_the_agent_states_both_laws_with_rule_tell_and_check():
    body = _read(AGENT)
    for law in ("## Jakob's law", "## Hick's law"):
        part = body.split(law, 1)[1].split("\n## ", 1)[0].split("\n# ", 1)[0]
        for field in ("**Rule:**", "**Slop tell:**", "**Check:**"):
            assert field in part, (law, field)
    low = body.lower()
    for needle in ("logo", "search", "cart", "native control", "existing pattern",
                   "one primary action", "default", "progressive disclosure"):
        assert needle in low, needle


def test_the_agent_loads_the_design_gate_and_reports_it():
    body = _read(AGENT)
    for skill in ("builder/anti-ai-slop", "builder/hig-taste", "builder/design-taste",
                  "builder/accessibility"):
        assert skill in body.split("# Skills", 1)[1], skill
    assert "design.md" in body, "must read the project's own design rules first"
    assert '"laws"' in body and '"slop_tells"' in body


def test_ui_only_builds_go_to_aos_design_on_opus():
    for prompt in UI_ONLY:
        p = _plan(prompt)
        stage = [s for s in p["stages"] if s["agent"] == "design"]
        assert stage and not [s for s in p["stages"] if s["agent"] == "builder"], prompt
        assert stage[0]["dispatch"] == "aos-design" and stage[0]["model"] == "opus", stage[0]
        assert "aos-builder" not in p["classification"]["dispatch"], p["classification"]["dispatch"]
        assert stage[0]["skills"], prompt
        build = [ph for ph in p["phases"] if ph["name"] == "build"][0]
        assert build["agents"] == ["design"] and build["dispatch"] == ["aos-design"], build


def test_mixed_and_backend_builds_stay_with_the_builder():
    for prompt in NOT_UI:
        agents = [s["agent"] for s in _plan(prompt)["stages"]]
        assert "design" not in agents, prompt


def test_ui_skills_are_open_to_the_design_agent():
    reg = router.load_registry()["skills"]
    for name in ("builder/anti-ai-slop", "builder/hig-taste", "builder/design-taste",
                 "builder/accessibility", "builder/frontend-engineering",
                 "builder/interaction-design", "builder/responsive-design"):
        assert "design" in reg[name]["agents"], name


def test_review_fixes_hold():
    body = _read(AGENT)
    assert "outrank every skill and the two laws" in body
    assert "logarithm" in body and "Hick-Hyman" in body
    assert "never preselect consent" in body
    assert '"use server"' in body and "`blocked`" in body
    assert "builder" in body.split('"next_action"', 1)[1].split("\n", 1)[0]
    assert '"design|builder"' in _read(os.path.join(PAYLOAD, "agents", "aos-design-critic.md"))


def test_hig_is_applied_and_mocks_are_clickable():
    body = _read(AGENT)
    hig = body.split("## Apple HIG, applied", 1)[1].split("\n# ", 1)[0]
    for needle in ("40px rows", "aria-current", "lead block", "inset grouped", "reduced motion",
                   "Dark", "the project's value wins"):
        assert needle in hig, needle
    mocks = body.split("## Mocks the owner can test", 1)[1].split("\n# ", 1)[0]
    assert "clickable" in mocks and "known-broken link" in mocks
    assert body.index("## Mocks the owner can test") < body.index("# Boundaries")
