"""`aos design`: the owner's UI standard as a command, not a routed skill."""
import os

from runtime import design, registry

PAYLOAD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "payload")


def test_every_part_ships():
    for name, (rel, _why) in design.PARTS.items():
        assert os.path.isfile(os.path.join(PAYLOAD, "design", rel)), name


def test_mode_classification():
    assert design.classify("build the admin dashboard for billing")[0] == "System"
    assert design.classify("redesign the landing page hero")[0] == "Public"
    assert design.classify("make it nicer")[0].startswith("Unclear")


def test_build_brief_names_the_gate_and_the_parts():
    b = design.brief("build the booking management portal")
    assert b["mode"] == "System"
    assert "Vercel" in b["references"] and "shadcn/ui (baseline)" in b["references"]
    assert [p["name"] for p in b["read"]][0] == "standard"
    assert "hierarchy" in b["gate"]


def test_audit_changes_nothing():
    b = design.brief("app/dashboard", action="audit")
    assert any("change nothing" in s.lower() for s in b["steps"])


def test_show_returns_text():
    assert "never" in design.show("never").lower()


def test_it_is_not_a_routed_skill():
    reg = registry.load(os.path.join(PAYLOAD, "skills", "registry.json"))
    assert not [n for n in reg.get("skills", {}) if "aos-design" in n]


def test_hig_and_clickable_mocks_are_part_of_the_standard():
    assert "hig" in design.PARTS
    b = design.brief("build the admin dashboard")
    assert "hig" in [p["name"] for p in b["read"]]
    text = design.show("hig")
    for needle in ("tables.md", "aria-current", "lead block", "inset grouped",
                   "clickable", "known-broken link"):
        assert needle in text, needle
    assert "the more specific part wins" in design.show("standard")
    assert "40px" in design.show("tables")


def test_the_design_agent_is_gone():
    agents = os.listdir(os.path.join(PAYLOAD, "agents"))
    assert "aos-design.md" not in agents and len([a for a in agents if a.startswith("aos-")]) == 9


def _brief(mission):
    import subprocess, sys
    r = subprocess.run([sys.executable, os.path.join(PAYLOAD, "runtime", "cli.py"), "brief",
                        mission, "--agent", "builder"], capture_output=True, text=True,
                       env=dict(os.environ, AOS_HOME=PAYLOAD))
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_ui_builder_brief_carries_the_design_brief():
    out = _brief("redesign the admin dashboard table and management pages")
    assert out.startswith("MISSION: ")
    assert "aos design 'redesign the admin dashboard table and management pages'" in out
    assert "scorecard" in out and "Mode: System" in out
    assert "aos design" not in _brief("add a rate limited login endpoint that writes to the database")


def _agent(name):
    with open(os.path.join(PAYLOAD, "agents", name), encoding="utf-8") as fh:
        return fh.read()


def test_builder_is_the_ui_ux_expert():
    b = _agent("aos-builder.md")
    ui = b.split("# UI and UX work", 1)[1].split("\n# ", 1)[0]
    for needle in ("aos design", "375", "1280", "dark", "scorecard", "partial"):
        assert needle in ui, needle
    assert '"design_scorecard"' in b and '"not_seen_in_browser"' in b


def test_critic_and_reviewer_score_with_aos_design_audit():
    for name in ("aos-design-critic.md", "aos-reviewer.md"):
        assert "aos design audit" in _agent(name), name


def test_layout_tables_and_states_parts_ship_and_are_read_for_system_work():
    for part, needles in {
        "layout": ("lead block", "summary", "side sheet", "bulk"),
        "tables": ("40px", "tabular", "right", "sticky", "density", "stack"),
        "states": ("skeleton", "empty", "error", "permission"),
    }.items():
        text = design.show(part).lower()
        for n in needles:
            assert n.lower() in text, (part, n)
    read = [p["name"] for p in design.brief("build the admin dashboard table")["read"]]
    assert {"layout", "tables", "states"} <= set(read)
    pub = [p["name"] for p in design.brief("redesign the landing page hero")["read"]]
    assert "tables" not in pub


def test_heuristics_references_and_slop_tells_are_covered():
    laws = design.show("laws")
    assert "Nielsen" in laws and "Gestalt" in laws
    ex = design.show("examples")
    for name in ("Material 3", "Carbon", "Fluent 2", "Atlassian", "Primer"):
        assert name in ex, name
    never = design.show("never").lower()
    for tell in ("indigo", "left border", "equal weight", "fake metrics"):
        assert tell in never, tell
    card = design.show("scorecard")
    assert "Layout" in card and "Tables" in card and "States" in card


def test_audit_reads_what_its_gate_scores():
    read = [p["name"] for p in design.brief("app/(admin)/admin/dashboard", action="audit")["read"]]
    assert {"scorecard", "layout", "tables", "states", "hig", "style"} <= set(read)


def test_review_fixes_hold():
    import glob
    for f in glob.glob(os.path.join(PAYLOAD, "design", "**", "*.md"), recursive=True):
        assert "/agentic-os:aos-design" not in open(f, encoding="utf-8").read(), f
    assert "36px" not in design.show("hig")            # header height lives in tables.md only
    assert "Layout/Tables/States" in design.show("standard")
    assert "Lucide outline icons only" not in design.show("scorecard")
    out = _brief('build the "users" table page')
    assert "aos design 'build the \"users\" table page'" in out, out


def test_level_one_ui_task_gets_no_design_brief():
    from runtime import workflow
    assert workflow.plan("fix typo in the settings page heading")["design"] is False
    assert workflow.plan("redesign the admin dashboard and its tables")["design"] is True
    assert "DESIGN:" not in _brief("fix typo in the settings page heading")


def test_undo_and_confirm_agree():
    for part in ("tables", "layout", "laws"):
        assert "Undo" in design.show(part), part
