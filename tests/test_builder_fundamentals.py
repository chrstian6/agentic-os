"""Builder fundamentals: algorithm choice, complexity at the real n, trade-offs, no over-building."""
import os

from helpers import PAYLOAD

from runtime import workflow  # noqa: E402

SKILL = os.path.join(PAYLOAD, "skills", "builder", "fundamentals", "SKILL.md")
BUILDER = os.path.join(PAYLOAD, "agents", "aos-builder.md")
SENIOR = os.path.join(PAYLOAD, "skills", "shared", "senior-engineer", "SKILL.md")


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _builder_skills(prompt):
    real = workflow.agent_mode
    workflow.agent_mode = lambda: "multi"
    try:
        p = workflow.plan(prompt)
    finally:
        workflow.agent_mode = real
    return {sk for s in p["stages"] if s["agent"] == "builder" for sk in s["skills"]}


def test_the_skill_maps_problem_shapes_to_algorithms():
    text = _read(SKILL).lower()
    for needle in ("hash", "binary search", "heap", "topological", "sweep", "bfs", "dijkstra",
                   "single pass", "idempoten", "in the database", "non-negative", "keyset", "o(n log k)"):
        assert needle in text, needle


def test_the_skill_sizes_complexity_to_the_real_n_and_names_overbuilding():
    text = _read(SKILL).lower()
    assert "o(n" in text and "real n" in text
    for tell in ("one implementation", "invalidat", "config", "dependency"):
        assert tell in text, tell


def test_the_skill_demands_a_tradeoff_line():
    text = _read(SKILL)
    assert "Chose " in text and "because" in text and "cost" in text.lower()


def test_the_builder_always_loads_it_and_reports_tradeoffs():
    text = _read(BUILDER)
    assert "Load builder/fundamentals on every task" in text
    assert '"tradeoffs"' in text, "output contract has no tradeoffs field"
    assert "30 years" in text


def test_the_senior_posture_is_thirty_years():
    assert "30 years" in _read(SENIOR).split("---", 2)[1]


def test_algorithm_shaped_tasks_route_it_to_the_builder():
    for prompt in ("dedupe a million customer emails before import",
                   "find the top 10 most bid lots across all events",
                   "order the migration jobs so each runs after its dependencies"):
        assert "builder/fundamentals" in _builder_skills(prompt), prompt


def test_ui_and_copy_tasks_do_not_route_it():
    for prompt in ("rename the sort column header", "show the top banner on the home page",
                   "add a retry button on the upload card", "fix the search box placeholder text",
                   "install the project dependencies", "make the cache badge smaller",
                   "fix the top nav padding", "update the search results empty-state copy",
                   "make the hero image large"):
        assert "builder/fundamentals" not in _builder_skills(prompt), prompt


def test_the_skill_never_asks_for_an_invented_figure():
    text = _read(SKILL).lower()
    assert "estimated" in text and "never invent a figure" in text and "filler" in text


def test_the_skill_teaches_bug_detection():
    text = _read(SKILL).lower()
    assert "## 6. detect bugs" in text
    for needle in ("off-by-one", "null", "await", "race", "swallow", "time zone", "float", "callers",
                   "read your own diff", "out-of-scope"):
        assert needle in text, needle


def test_the_builder_hunts_bugs_before_hand_back():
    text = _read(BUILDER)
    assert "hunt for bugs" in text.lower()
    assert '"bugs_found"' in text, "output contract has no bugs_found field"
