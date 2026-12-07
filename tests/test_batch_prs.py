"""Changes ship as one PR per batch, not one PR per task: every PR into the base runs CI."""
import os

from helpers import PAYLOAD
from test_hooks import ctx


def _read(*parts):
    with open(os.path.join(PAYLOAD, *parts)) as f:
        return f.read()


def test_hook_tells_the_agent_to_batch_not_to_merge_each_task():
    c = ctx("add pagination to the users endpoint and cover it with tests")
    assert "batch branch" in c, c[-600:]
    assert "until the owner says ship" in c
    assert "merge it (or state why not)" not in c


def test_github_skill_teaches_one_pr_per_batch():
    s = _read("skills", "shared", "github-workflow", "SKILL.md")
    assert "One PR per batch" in s
    assert "One branch per task" not in s
    assert "Small PRs: one concern" not in s


def test_orchestrator_and_block_carry_the_batch_rule():
    assert "One PR per batch" in _read("agents", "aos-orchestrator.md")
    assert "One PR per batch" in _read("CLAUDE.block.md")
