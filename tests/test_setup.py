"""`agentic-os setup` turns four onboarding answers into a working, configured install."""
import json
import os
import re
import subprocess
import sys

from helpers import DIST, rm, tmpdir, write

sys.path.insert(0, os.path.join(DIST, "installer"))
import installer  # noqa: E402


def _project():
    d = tmpdir()
    write(os.path.join(d, "package.json"), '{"name":"x"}')
    return d


def _cfg(d, name):
    return json.load(open(os.path.join(d, ".claude", "agentic-os", "config", name)))


def _model(d, role):
    text = open(os.path.join(d, ".claude", "agents", "aos-%s.md" % role)).read()
    return re.search(r"^model: (\S+)", text, re.M).group(1)


def _setup(d, *args):
    return installer.main(["setup", "--project", d, "--quiet"] + list(args))


def test_setup_installs_and_writes_every_answer():
    d, vault = _project(), tmpdir()
    try:
        assert _setup(d, "--mode", "multi", "--models", "cost",
                      "--vault", vault, "--vault-folder", "Acme") == 0
        assert _cfg(d, "auto.json")["agent_mode"] == "multi"
        mem = _cfg(d, "memory.json")
        assert mem["vault_root"] == vault and mem["project_folder"] == "Acme", mem
        assert _model(d, "builder") == "sonnet"
        assert _model(d, "reviewer") == "opus", "cost keeps review on the strong model"
        assert _cfg(d, "models.json")["agent_preferred_tier"]["builder"] == "BALANCED"
        assert installer.Install(d, quiet=True).doctor()["ok"]
    finally:
        rm(d)
        rm(vault)


def test_the_model_choice_survives_an_update():
    d = _project()
    try:
        assert _setup(d, "--models", "cost") == 0
        installer.main(["update", "--project", d, "--quiet"])
        assert _model(d, "builder") == "sonnet", "update reset the builder model"
        assert installer.Install(d, quiet=True).doctor()["ok"]
    finally:
        rm(d)


def test_quality_restores_the_default_models_and_skip_leaves_memory_alone():
    d = _project()
    try:
        assert _setup(d, "--models", "cost") == 0
        assert _setup(d, "--models", "quality", "--mode", "single") == 0
        assert _model(d, "builder") == "opus"
        assert _cfg(d, "models.json")["agent_preferred_tier"]["builder"] == "DEEP"
        assert _cfg(d, "auto.json")["agent_mode"] == "single"
        assert _cfg(d, "memory.json")["vault_root"] == ""
    finally:
        rm(d)


def test_a_missing_vault_is_refused_before_anything_is_installed():
    d = _project()
    try:
        assert _setup(d, "--vault", os.path.join(d, "no-such-vault")) == 2
        assert not os.path.exists(os.path.join(d, ".claude", "agentic-os"))
    finally:
        rm(d)


def test_setup_command_asks_then_runs_only_the_installer():
    with open(os.path.join(DIST, "commands", "setup.md")) as f:
        head, body = f.read().split("---", 2)[1:]
    allowed = re.search(r"allowed-tools:(.*)", head).group(1)
    assert "Bash(${CLAUDE_PLUGIN_ROOT}/bin/agentic-os setup:*)" in allowed, allowed
    assert allowed.count("Bash(") == 1, allowed
    assert "AskUserQuestion" in allowed and "AskUserQuestion" in body, (head, body)
    for flag in ("--project", "--mode", "--models", "--vault"):
        assert flag in body, flag


def test_cli_setup_runs_from_the_distribution():
    d = _project()
    try:
        r = subprocess.run([os.path.join(DIST, "bin", "agentic-os"), "setup", "--project", d,
                            "--mode", "single", "--models", "quality"],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "Restart Claude Code" in r.stdout and "/agentic-os:aos" in r.stdout, r.stdout
    finally:
        rm(d)
