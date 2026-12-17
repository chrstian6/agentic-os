"""Shared helpers for the walkie tests: a throwaway git repo and a tiny assertion runner."""
import os
import subprocess
import sys

ROOT = os.environ.get("AOS_HOME") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["AOS_HOME"] = ROOT
sys.path.insert(0, ROOT)

# Built at run time so this file never holds a literal that secret scanners flag.
FAKE_TOKEN = "gh" + "p_" + "a1B2c3D4e5F6g7H8i9J0k1L2"


def make_repo(tmp, name="repo"):
    path = os.path.join(tmp, name)
    os.makedirs(path)
    for cmd in (["init", "-q"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
                                 "--allow-empty", "-m", "i"]):
        subprocess.run(["git"] + cmd, cwd=path, check=True, capture_output=True)
    return os.path.realpath(path)


def run(tests):
    failed = 0
    for fn in tests:
        try:
            fn()
            print("ok   " + fn.__name__)
        except Exception as exc:               # noqa: BLE001 - report every failure, keep going
            failed += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("%d/%d passed" % (len(tests) - failed, len(tests)))
    return 1 if failed else 0
