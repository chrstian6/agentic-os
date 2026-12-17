"""Walkie phase 6: git hooks for the owner's own commands. Temp repos only; never a real repo.
    python3 tests/test_walkie_githooks.py
"""
import os
import stat
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _walkie_lib import ROOT, make_repo, run  # noqa: E402
from runtime import walkie  # noqa: E402

NAMES = ("post-checkout", "post-merge", "pre-push")


def clean_env():
    return {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}


def git(repo, *args, check=True, env=None):
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t"] + list(args), cwd=repo,
                       capture_output=True, text=True, env=env or dict(clean_env(), AOS_HOME=ROOT))
    if check and r.returncode:
        raise AssertionError("git %s: %s" % (" ".join(args), r.stderr))
    return r


def hooks_dir(repo):
    return os.path.join(repo, ".git", "hooks")


def events(repo):
    conn = walkie.open_db(repo)[0]
    return [(r[0], r[1], r[2]) for r in conn.execute("select e.kind, e.text, e.session_id from events e")]


def install(repo):
    return walkie.cli("git-hooks", ["install"], repo)


def bare_remote(tmp):
    path = os.path.join(tmp, "remote.git")
    subprocess.run(["git", "init", "-q", "--bare", path], check=True, capture_output=True)
    return path


def test_install_posts_owner_events_for_checkout_merge_push():
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo(tmp)
        remote = bare_remote(tmp)
        git(repo, "remote", "add", "origin", remote)
        install(repo)
        for n in NAMES:
            p = os.path.join(hooks_dir(repo), n)
            assert os.stat(p).st_mode & stat.S_IXUSR, n
        git(repo, "checkout", "-q", "-b", "feat/z")
        git(repo, "commit", "-q", "--allow-empty", "-m", "z")
        git(repo, "checkout", "-q", "-")
        git(repo, "merge", "-q", "--no-ff", "-m", "m", "feat/z")
        git(repo, "push", "-q", "origin", "feat/z")
        got = events(repo)
        kinds = [k for k, _, _ in got]
        assert "branch" in kinds and "merge" in kinds and "push" in kinds, got
        assert all(s == "owner" for _, _, s in got), got
        assert any("feat/z" in t for k, t, _ in got if k == "push"), got
        assert all(len(t) <= 300 for _, t, _ in got)


def test_existing_hooks_are_chained_and_restored_exactly():
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo(tmp)
        marker = os.path.join(tmp, "ran-post-checkout")
        body = "#!/bin/sh\necho ran > %s\n" % marker
        p = os.path.join(hooks_dir(repo), "post-checkout")
        with open(p, "w") as fh:
            fh.write(body)
        os.chmod(p, 0o751)
        mode = os.stat(p).st_mode
        install(repo)
        assert os.path.exists(p + ".pre-walkie")
        git(repo, "checkout", "-q", "-b", "x")
        assert os.path.exists(marker), "the original hook did not run"
        assert any(k == "branch" for k, _, _ in events(repo))
        walkie.cli("git-hooks", ["uninstall"], repo)
        assert open(p).read() == body and os.stat(p).st_mode == mode
        assert not os.path.exists(p + ".pre-walkie")
        assert sorted(os.listdir(hooks_dir(repo))) == ["post-checkout"] or \
            all(n.endswith(".sample") or n == "post-checkout" for n in os.listdir(hooks_dir(repo)))


def test_pre_push_chain_keeps_exit_code_and_stdin():
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo(tmp)
        remote = bare_remote(tmp)
        git(repo, "remote", "add", "origin", remote)
        seen = os.path.join(tmp, "stdin.txt")
        p = os.path.join(hooks_dir(repo), "pre-push")
        with open(p, "w") as fh:
            fh.write("#!/bin/sh\ncat > %s\nexit 7\n" % seen)
        os.chmod(p, 0o755)
        install(repo)
        r = git(repo, "push", "origin", "HEAD:refs/heads/blocked", check=False)
        assert r.returncode != 0, "the original pre-push veto must still stop the push"
        assert "refs/heads/blocked" in open(seen).read(), "the original must still get stdin"
        assert not any(k == "push" for k, _, _ in events(repo)), "a vetoed push posts nothing"
        with open(p + ".pre-walkie", "w") as fh:
            fh.write("#!/bin/sh\ncat > %s\nexit 0\n" % seen)
        r = git(repo, "push", "-q", "origin", "HEAD:refs/heads/fine", check=False)
        assert r.returncode == 0, r.stderr
        assert any(k == "push" and "fine" in t for k, t, _ in events(repo))


def test_install_and_uninstall_are_idempotent_and_leave_no_trace():
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo(tmp)
        before = sorted(os.listdir(hooks_dir(repo)))
        install(repo)
        first = {n: open(os.path.join(hooks_dir(repo), n)).read() for n in NAMES}
        install(repo)
        assert {n: open(os.path.join(hooks_dir(repo), n)).read() for n in NAMES} == first
        assert not any(f.endswith(".pre-walkie") for f in os.listdir(hooks_dir(repo)))
        walkie.cli("git-hooks", ["uninstall"], repo)
        walkie.cli("git-hooks", ["uninstall"], repo)
        assert sorted(os.listdir(hooks_dir(repo))) == before


def test_install_twice_over_an_existing_hook_keeps_the_original():
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo(tmp)
        p = os.path.join(hooks_dir(repo), "post-merge")
        with open(p, "w") as fh:
            fh.write("#!/bin/sh\necho orig\n")
        os.chmod(p, 0o755)
        install(repo)
        install(repo)
        assert open(p + ".pre-walkie").read() == "#!/bin/sh\necho orig\n"
        walkie.cli("git-hooks", ["uninstall"], repo)
        assert open(p).read() == "#!/bin/sh\necho orig\n"


def test_core_hookspath_is_respected():
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo(tmp)
        custom = os.path.join(tmp, "myhooks")
        os.makedirs(custom)
        git(repo, "config", "core.hooksPath", custom)
        install(repo)
        assert all(os.path.exists(os.path.join(custom, n)) for n in NAMES)
        assert not any(os.path.exists(os.path.join(hooks_dir(repo), n)) for n in NAMES)
        walkie.cli("git-hooks", ["uninstall"], repo)
        assert not any(os.path.exists(os.path.join(custom, n)) for n in NAMES)


def test_event_command_refuses_secrets_and_odd_kinds():
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo(tmp)
        assert "kind must be" in walkie.cli("event", ["evil", "x"], repo)
        from _walkie_lib import FAKE_TOKEN
        walkie.cli("event", ["push", FAKE_TOKEN], repo)
        assert events(repo) == []


def test_repair_post_hooks_exit_with_the_chained_hook_code():
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo(tmp)
        for n in ("post-checkout", "post-merge"):
            p = os.path.join(hooks_dir(repo), n)
            with open(p, "w") as fh:
                fh.write("#!/bin/sh\nexit 5\n")
            os.chmod(p, 0o755)
        install(repo)
        assert git(repo, "checkout", "-q", "-b", "x", check=False).returncode != 0   # git maps a failing hook to 1
        assert any(k == "branch" for k, _, _ in events(repo)), "the event still posts"
        # git ignores post-merge's exit status, so run the stub itself
        r = subprocess.run([os.path.join(hooks_dir(repo), "post-merge"), "0"], cwd=repo, capture_output=True)
        assert r.returncode == 5, r.returncode


def test_repair_claude_sessions_own_git_commands_do_not_double_post():
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo(tmp)
        remote = bare_remote(tmp)
        git(repo, "remote", "add", "origin", remote)
        install(repo)
        env = dict(clean_env(), AOS_HOME=ROOT, CLAUDECODE="1")
        git(repo, "checkout", "-q", "-b", "y", env=env)
        git(repo, "commit", "-q", "--allow-empty", "-m", "c", env=env)
        git(repo, "checkout", "-q", "-", env=env)
        git(repo, "merge", "-q", "--no-ff", "-m", "m", "y", env=env)
        git(repo, "push", "-q", "origin", "y", env=env)
        assert events(repo) == [], events(repo)
        git(repo, "push", "-q", "origin", "HEAD:refs/heads/mine")
        assert any(k == "push" for k, _, _ in events(repo))

if __name__ == "__main__":
    sys.exit(run([v for k, v in sorted(globals().items()) if k.startswith("test_")]))
