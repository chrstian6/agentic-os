"""A built graphify graph is queried before grep, its answers are checked, and a stale one is named."""
import os
import subprocess

from helpers import PAYLOAD, rm, tmpdir, write
from runtime import router
from test_hooks import run

SKILL = "shared/codebase-graph"

GRAPH_QUESTIONS = (
    "what calls place_bid",
    "where is it defined, the invoice total helper",
    "what calls the payments module from checkout",
    "trace the data flow from the bid form to the database",
    "explain the architecture of the auction close service",
    "which files depend on lib/auth",
    "what depends on the orders repository",
    "find every caller of getUser",
    "what uses the notification outbox",
    "who uses the orders repository",
    "query the knowledge graph for the bidding engine",
    "use graphify to find how listings reach the search index",
)

UNRELATED = (
    "fix the outbid email template copy",
    "redesign the settings page layout",
    "add an index to the bids table",
    "make the bid button sapphire",
    "write a migration that adds a paid_at column",
    "sort the bids list by amount",
    "draw a bar chart of monthly revenue",
    "the dependency array of this useEffect is wrong",
    "this function depends on the env var being set",
    "redesign the admin architecture page",
    "how does the bid button look on mobile",
    "where is the bug in this test",
    "fix the typo where is misspelled",
    "how does the countdown animation feel",
    "which files changed in this PR",
    "fix the eslint error: x is defined but never used",
    "the variable is defined twice in this file",
    "the app connects to the database slowly",
    "fix the websocket that fails to connect to the server",
)


def test_graph_questions_load_it_for_the_agents_that_read_code():
    for task in GRAPH_QUESTIONS:
        for agent in ("analyst", "builder", "repairer", "reviewer"):
            r = router.route(task, agent=agent)
            assert SKILL in r["loaded"], (task, agent, r["loaded"])


def test_unrelated_tasks_do_not_load_it():
    for task in UNRELATED:
        r = router.route(task, agent="builder")
        assert SKILL not in r["loaded"], (task, r["loaded"])


def test_skill_queries_first_checks_the_file_and_never_builds_unasked():
    s = open(os.path.join(PAYLOAD, "skills", "shared", "codebase-graph", "SKILL.md")).read()
    for clause in ("graphify-out/graph.json", "graphify query", "graphify path",
                   "graphify explain", "a lead, not a fact", "Read the file",
                   "Never build or rebuild the graph", "no graph", "INFERRED",
                   "AMBIGUOUS", "never proves absence", "folder that holds"):
        assert clause in s, clause


def _repo(committed=None):
    d = tmpdir()
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t")
    write(os.path.join(d, "a.py"), "x = 1\n")
    dated = dict(env, GIT_AUTHOR_DATE=committed, GIT_COMMITTER_DATE=committed) if committed else env
    for cmd in (["git", "init", "-q"], ["git", "add", "a.py"], ["git", "commit", "-qm", "a"]):
        subprocess.run(cmd, cwd=d, check=True, capture_output=True, env=dated)
    if committed:
        # HEAD moves now onto the old commit, as a pull or a branch switch does.
        subprocess.run(["git", "checkout", "-qb", "later"], cwd=d, check=True,
                       capture_output=True, env=env)
    return d


def _session(cwd):
    return run("session_start.py", {"cwd": cwd})["hookSpecificOutput"]["additionalContext"]


def test_session_start_names_a_fresh_graph():
    d = _repo()
    try:
        write(os.path.join(d, "graphify-out", "graph.json"), "{}")
        c = _session(d)
        assert "Code graph: graphify-out/graph.json" in c, c
        assert "older than" not in c
    finally:
        rm(d)


def test_session_start_warns_when_the_graph_predates_the_last_commit():
    d = _repo()
    try:
        g = write(os.path.join(d, "graphify-out", "graph.json"), "{}")
        os.utime(g, (1, 1))
        c = _session(d)
        assert "Code graph: graphify-out/graph.json" in c and "older than the checkout" in c, c
    finally:
        rm(d)


def test_session_start_warns_when_head_moved_to_older_commits_after_the_build():
    d = _repo(committed="2000-01-01T00:00:00")
    try:
        g = write(os.path.join(d, "graphify-out", "graph.json"), "{}")
        os.utime(g, (946771200 + 86400 * 365 * 10,) * 2)
        assert "older than the checkout" in _session(d)
    finally:
        rm(d)


def test_researcher_without_bash_does_not_get_it():
    r = router.route("what calls place_bid", agent="researcher")
    assert SKILL not in r["loaded"], r["loaded"]


def test_session_start_says_nothing_without_a_graph():
    d = _repo()
    try:
        assert "Code graph" not in _session(d)
    finally:
        rm(d)
