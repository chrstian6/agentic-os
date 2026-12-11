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
    assert sorted(re.findall(r"Bash\(([^)]*)\)", allowed)) == [
        "${CLAUDE_PLUGIN_ROOT}/bin/agentic-os setup:*", "git rev-parse --show-toplevel"], allowed
    assert "never `~`" in body and "plain text" in body, body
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


def _leftovers(d):
    root = os.path.join(d, ".claude", "agentic-os")
    return [os.path.join(dp, f) for dp, _d, fs in os.walk(root) for f in fs if f.endswith(".new")]


def test_a_fresh_setup_leaves_no_new_files_and_says_no_conflict():
    d = _project()
    try:
        r = subprocess.run([os.path.join(DIST, "bin", "agentic-os"), "setup", "--project", d,
                            "--mode", "multi", "--models", "cost"], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "kept user-modified" not in r.stdout, r.stdout
        assert _leftovers(d) == [], _leftovers(d)
        assert installer.Install(d, quiet=True).doctor()["ok"]
    finally:
        rm(d)


def test_setup_keeps_other_role_choices_and_tolerates_a_trimmed_models_json():
    d = _project()
    try:
        installer.main(["install", "--project", d, "--quiet"])
        path = os.path.join(d, ".claude", "agentic-os", "config", "models.json")
        cfg = json.load(open(path))
        cfg.pop("agent_preferred_tier")
        cfg["agent_models"] = {"tester": "haiku"}
        json.dump(cfg, open(path, "w"))
        assert _setup(d, "--models", "cost") == 0
        assert _cfg(d, "models.json")["agent_models"] == {"tester": "haiku", "builder": "sonnet"}
        assert _model(d, "builder") == "sonnet" and _model(d, "tester") == "haiku"
    finally:
        rm(d)


def test_a_tilde_project_path_is_expanded_not_created():
    home, cwd = tmpdir(), tmpdir()
    old_home, old_cwd = os.environ.get("HOME"), os.getcwd()
    try:
        os.environ["HOME"] = home
        os.chdir(cwd)
        assert installer.Install("~", quiet=True).project == os.path.realpath(home) or \
            installer.Install("~", quiet=True).project == home
        assert not os.path.exists(os.path.join(cwd, "~"))
    finally:
        os.chdir(old_cwd)
        if old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = old_home
        rm(home)
        rm(cwd)


def test_next_names_the_installed_aos_path():
    d = _project()
    try:
        r = subprocess.run([os.path.join(DIST, "bin", "agentic-os"), "setup", "--project", d],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        assert os.path.join(".claude", "agentic-os", "bin", "aos") in r.stdout, r.stdout
        assert "unchanged" in r.stdout, r.stdout
    finally:
        rm(d)


def test_rerun_and_update_after_setup_stay_clean_and_keep_the_answers():
    d, vault = _project(), tmpdir()
    try:
        assert _setup(d, "--mode", "multi", "--models", "quality", "--vault", vault) == 0
        r = subprocess.run([os.path.join(DIST, "bin", "agentic-os"), "setup", "--project", d,
                            "--mode", "single", "--models", "cost"], capture_output=True, text=True)
        assert r.returncode == 0 and "kept user-modified" not in r.stdout, r.stdout
        u = subprocess.run([os.path.join(DIST, "bin", "agentic-os"), "update", "--project", d],
                           capture_output=True, text=True)
        assert u.returncode == 0 and "kept user-modified" not in u.stdout, u.stdout
        assert _leftovers(d) == [], _leftovers(d)
        assert _cfg(d, "auto.json")["agent_mode"] == "single"
        assert _model(d, "builder") == "sonnet"
        assert _cfg(d, "memory.json")["vault_root"] == vault, "a re-run without --vault keeps it"
        assert installer.Install(d, quiet=True).doctor()["ok"]
    finally:
        rm(d)
        rm(vault)


def test_shipped_config_changes_still_reach_a_set_up_install():
    d = _project()
    try:
        assert _setup(d, "--models", "cost") == 0
        inst = installer.Install(d, quiet=True)
        m = inst.manifest()
        path = os.path.join(inst.root, "config", "models.json")
        assert m["files"][inst._rel(path)] == installer.sha(path), \
            "models.json reads as a user edit, so upstream changes would be held back"
    finally:
        rm(d)


def test_a_later_hand_edit_beats_the_setup_answer():
    d = _project()
    try:
        assert _setup(d, "--mode", "multi") == 0
        path = os.path.join(d, ".claude", "agentic-os", "config", "auto.json")
        cfg = json.load(open(path))
        cfg["agent_mode"] = "single"
        json.dump(cfg, open(path, "w"))
        installer.main(["update", "--project", d, "--quiet"])
        assert _cfg(d, "auto.json")["agent_mode"] == "single", "update reverted the user's edit"
    finally:
        rm(d)


def test_a_corrupt_setup_file_is_reported_not_silently_replaced():
    d = _project()
    try:
        assert _setup(d, "--mode", "multi", "--models", "cost") == 0
        with open(os.path.join(d, ".claude", "agentic-os", "config", "setup.json"), "w") as fh:
            fh.write("{not json")
        r = subprocess.run([os.path.join(DIST, "bin", "agentic-os"), "setup", "--project", d,
                            "--mode", "single"], capture_output=True, text=True)
        assert r.returncode == 2 and "setup.json" in r.stderr, (r.stdout, r.stderr)
        u = subprocess.run([os.path.join(DIST, "bin", "agentic-os"), "update", "--project", d],
                           capture_output=True, text=True)
        assert "setup.json" in u.stdout + u.stderr, u.stdout + u.stderr
    finally:
        rm(d)


def test_an_explicit_setup_rerun_beats_an_earlier_hand_edit():
    d = _project()
    try:
        assert _setup(d, "--mode", "multi") == 0
        path = os.path.join(d, ".claude", "agentic-os", "config", "auto.json")
        cfg = json.load(open(path))
        cfg["agent_mode"] = "single"
        json.dump(cfg, open(path, "w"))
        assert _setup(d, "--mode", "multi") == 0
        assert _cfg(d, "auto.json")["agent_mode"] == "multi"
    finally:
        rm(d)


def test_a_rerun_only_overrides_the_answers_it_was_given():
    d = _project()
    try:
        assert _setup(d, "--mode", "multi", "--models", "cost") == 0
        agent = os.path.join(d, ".claude", "agentic-os", "config", "models.json")
        cfg = json.load(open(agent))
        cfg["agent_models"]["builder"] = "haiku"
        json.dump(cfg, open(agent, "w"))
        assert _setup(d, "--mode", "single") == 0
        assert _model(d, "builder") == "haiku", "a mode-only rerun undid the model hand edit"
        assert _cfg(d, "auto.json")["agent_mode"] == "single"
    finally:
        rm(d)
