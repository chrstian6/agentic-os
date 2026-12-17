"""Claims keep their public API but live in the walkie DB, not aos-claims.json.
    python3 tests/test_walkie_claims.py
"""
import os
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _walkie_lib import make_repo, run  # noqa: E402
from runtime import claims  # noqa: E402


def _common(repo):
    return os.path.join(repo, ".git")


def test_claim_stored_in_walkie_db():
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo(tmp)
        claims.record(repo, "sess-A", os.path.join(repo, "src", "a.ts"), now=1000.0)
        assert not os.path.exists(os.path.join(_common(repo), "aos-claims.json")), "json still written"
        db = sqlite3.connect(os.path.join(_common(repo), "aos-walkie.db"))
        rows = db.execute("select session_id, path from claims").fetchall()
        assert rows == [("sess-A", "src/a.ts")], rows


def test_others_and_summary():
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo(tmp)
        claims.record(repo, "sess-A", os.path.join(repo, "a.ts"), now=1000.0)
        claims.record(repo, "sess-A", os.path.join(repo, "b.ts"), now=1010.0)
        claims.record(repo, "sess-B", os.path.join(repo, "c.ts"), now=1020.0)
        rows = claims.others(repo, "sess-B", now=1030.0)
        assert [r["session"] for r in rows] == ["sess-A"]
        assert set(rows[0]["files"]) == {"a.ts", "b.ts"} and rows[0]["top"] == repo
        assert len(claims.others(repo, None, now=1030.0)) == 2


def test_expiry_after_two_hours():
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo(tmp)
        claims.record(repo, "sess-A", os.path.join(repo, "a.ts"), now=1000.0)
        assert claims.others(repo, "sess-B", now=1000.0 + 2 * 3600 + 1) == []


def test_end_to_end_warning_from_other_session():
    import time
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo(tmp)
        target = os.path.join(repo, "lib", "x.ts")
        claims.record(repo, "sess-A", target, now=time.time())
        text = claims.warning(repo, "sess-B", target)
        assert "lib/x.ts was edited by another session" in text and "sess-" in text, text
        assert claims.warning(repo, "sess-A", target) == ""
        assert "lib/x.ts" in claims.summary(repo, "sess-B")


def test_worktree_shares_claims():
    import subprocess
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo(tmp)
        wt = os.path.join(tmp, "wt")
        subprocess.run(["git", "worktree", "add", "-q", "-b", "other", wt], cwd=repo, check=True,
                       capture_output=True)
        wt = os.path.realpath(wt)
        claims.record(wt, "sess-A", os.path.join(wt, "same.ts"))
        assert "same.ts" in claims.warning(repo, "sess-B", os.path.join(repo, "same.ts"))


if __name__ == "__main__":
    sys.exit(run([test_claim_stored_in_walkie_db, test_others_and_summary, test_expiry_after_two_hours,
                  test_end_to_end_warning_from_other_session, test_worktree_shares_claims]))
