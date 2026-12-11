"""The repo installs as a Claude Code plugin, and /aos runs the aos CLI."""
import json
import os
import re
import subprocess

from helpers import rm, tmpdir, write

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _json(*parts):
    with open(os.path.join(ROOT, *parts)) as f:
        return json.load(f)


def _command():
    with open(os.path.join(ROOT, "commands", "aos.md")) as f:
        text = f.read()
    head, body = text.split("---", 2)[1:]
    return head, body


def test_plugin_manifest_matches_version():
    p = _json(".claude-plugin", "plugin.json")
    version = open(os.path.join(ROOT, "VERSION")).read().strip()
    assert p["name"] == "agentic-os" and p["version"] == version, p


def test_marketplace_lists_this_repo_as_the_plugin():
    m = _json(".claude-plugin", "marketplace.json")
    plugins = {x["name"]: x for x in m["plugins"]}
    assert plugins["agentic-os"]["source"] == "./", m


def test_aos_command_allows_only_its_own_launcher():
    head, body = _command()
    assert "description:" in head and "argument-hint:" in head, head
    assert "status" not in head.split("argument-hint:")[1].splitlines()[0], head
    allowed = re.search(r"allowed-tools:(.*)", head).group(1)
    assert "Bash(${CLAUDE_PLUGIN_ROOT}/bin/aos:*)" in allowed, allowed
    assert allowed.count("Bash(") == 1, allowed


def test_arguments_never_reach_an_inline_shell():
    # Raw $ARGUMENTS in !`...` breaks on an apostrophe and lets the shell read ; and $( ).
    head, body = _command()
    for inline in re.findall(r"!`([^`]*)`", body):
        assert "$ARGUMENTS" not in inline and "$1" not in inline, inline
    assert "${CLAUDE_PLUGIN_ROOT}/bin/aos" in body and "$ARGUMENTS" in body, body
    assert "quote" in body.lower(), body
    assert "--flags" in body and "--agent builder" in body, body


def _launch(cwd, *args, home=None, launcher=None):
    env = dict(os.environ, CLAUDE_PLUGIN_ROOT=ROOT, HOME=home or tmpdir())
    env.pop("AOS_HOME", None)
    return subprocess.run([launcher or os.path.join(ROOT, "bin", "aos")] + list(args), cwd=cwd,
                          env=env, capture_output=True, text=True)


def test_launcher_runs_the_plugin_runtime_outside_any_install():
    d = tmpdir()
    try:
        r = _launch(d, "plan", "fix a typo in the README")
        assert r.returncode == 0, r.stderr
        assert '"classification"' in r.stdout, r.stdout[:300]
    finally:
        rm(d)


def test_launcher_prefers_the_project_install():
    d = tmpdir()
    try:
        fake = os.path.join(d, ".claude", "agentic-os", "bin", "aos")
        write(fake, "#!/usr/bin/env bash\necho project-install \"$@\"\n")
        os.chmod(fake, 0o755)
        r = _launch(d, "plan", "x")
        assert r.returncode == 0 and r.stdout.strip() == "project-install plan x", r
    finally:
        rm(d)


def _fake(path, label):
    write(path, "#!/usr/bin/env bash\necho %s \"$@\"\n" % label)
    os.chmod(path, 0o755)


def test_launcher_finds_the_project_install_from_a_subfolder():
    d = tmpdir()
    try:
        _fake(os.path.join(d, ".claude", "agentic-os", "bin", "aos"), "project-install")
        sub = os.path.join(d, "src", "deep")
        os.makedirs(sub)
        r = _launch(sub, "plan", "x")
        assert r.returncode == 0 and r.stdout.strip() == "project-install plan x", r
    finally:
        rm(d)


def test_launcher_falls_back_to_the_global_install():
    d, home = tmpdir(), tmpdir()
    try:
        _fake(os.path.join(home, ".claude", "agentic-os", "bin", "aos"), "global-install")
        r = _launch(d, "plan", "x", home=home)
        assert r.returncode == 0 and r.stdout.strip() == "global-install plan x", r
    finally:
        rm(d)
        rm(home)


def test_launcher_works_through_a_symlink_and_keeps_an_apostrophe():
    d = tmpdir()
    try:
        link = os.path.join(d, "aoslink")
        os.symlink(os.path.join(ROOT, "bin", "aos"), link)
        r = _launch(d, "brief", "fix the user's login", "--agent", "builder", launcher=link)
        assert r.returncode == 0 and "user's login" in r.stdout, (r.stdout[:300], r.stderr)
    finally:
        rm(d)


def test_launcher_survives_an_unset_home():
    d = tmpdir()
    try:
        env = dict(os.environ)
        env.pop("HOME", None)
        env.pop("AOS_HOME", None)
        r = subprocess.run([os.path.join(ROOT, "bin", "aos"), "brief", "fix the login bug", "--agent", "builder"],
                           cwd=d, env=env, capture_output=True, text=True)
        assert r.returncode == 0 and "MISSION: fix the login bug" in r.stdout, (r.stdout, r.stderr)
    finally:
        rm(d)
