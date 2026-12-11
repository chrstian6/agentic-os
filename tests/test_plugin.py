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
    allowed = re.search(r"allowed-tools:(.*)", head).group(1)
    assert "Bash(${CLAUDE_PLUGIN_ROOT}/bin/aos:*)" in allowed, allowed
    assert allowed.count("Bash(") == 1, allowed
    assert "!`${CLAUDE_PLUGIN_ROOT}/bin/aos $ARGUMENTS`" in body, body


def _launch(cwd, *args):
    env = dict(os.environ, CLAUDE_PLUGIN_ROOT=ROOT)
    env.pop("AOS_HOME", None)
    return subprocess.run([os.path.join(ROOT, "bin", "aos")] + list(args), cwd=cwd,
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
