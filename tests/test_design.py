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
