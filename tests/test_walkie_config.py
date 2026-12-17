"""Walkie's project-specific names (migrations folder, migration and gate commands) are config keys."""
import os
import tempfile

import _walkie_lib  # noqa: F401  (sets AOS_HOME and sys.path)
from helpers import tmpdir, rm, write
from test_walkie_watch import T, evs, pair, post, put, write as wrote

from runtime import walkie


def _with_cfg(over, fn):
    real = walkie.cfg
    walkie.cfg = lambda: dict(real(), **over)
    try:
        return fn()
    finally:
        walkie.cfg = real


def test_defaults_keep_the_current_values():
    c = walkie.cfg()
    assert c["migrations_dir"] == "supabase/migrations"
    assert c["migration_commands"] == ["migrate:neon", "ship:migration", "ship-migration.sh"]
    assert c["gate_patterns"] == ["gate:*", "gate.sh"]


def test_custom_migrations_dir_drives_events_and_numbering():
    def go():
        with tempfile.TemporaryDirectory() as tmp:
            repo, conn = pair(tmp)
            put(repo, "db/migrate/0007_a.sql", "select 1;")
            wrote(repo, "A", "db/migrate/0007_a.sql")
            assert evs(conn) == [("migration", "wrote db/migrate/0007_a.sql")], evs(conn)
            from runtime import walkie_watch
            assert walkie_watch.reserve_migration(conn, "A", [repo], T) == "0008"
    _with_cfg({"migrations_dir": "db/migrate"}, go)


def test_custom_migration_command_and_gate_pattern():
    def go():
        with tempfile.TemporaryDirectory() as tmp:
            repo, conn = pair(tmp)
            post(repo, "A", "npm run db:push")
            post(repo, "A", "npm run check:all", {"exit_code": 0})
            post(repo, "A", "npm run migrate:neon")
            got = evs(conn)
            assert got[0][0] == "migration" and "db:push" in got[0][1], got
            assert got[1] == ("gate", "check:all passed"), got
            assert len(got) == 2, got
    _with_cfg({"migration_commands": ["db:push"], "gate_patterns": ["check:*"]}, go)


def test_walkie_json_ships_the_keys():
    import json
    with open(os.path.join(_walkie_lib.ROOT, "config", "walkie.json")) as fh:
        c = json.load(fh)
    assert {"migrations_dir", "migration_commands", "gate_patterns"} <= set(c)


def _cfg_from(content):
    """walkie.cfg() reading `content` as config/walkie.json."""
    import json
    d = tmpdir()
    try:
        write(os.path.join(d, "config", "walkie.json"), json.dumps(content))
        real = walkie.ROOT
        walkie.ROOT = d
        try:
            return walkie.cfg()
        finally:
            walkie.ROOT = real
    finally:
        rm(d)


def test_a_config_value_of_the_wrong_type_falls_back_to_the_default():
    c = _cfg_from({"gate_patterns": "gate:*", "migrations_dir": 5, "migration_commands": [1],
                   "ttl_hours": "24", "enabled": 1, "live_minutes": True, "remote_branches": "origin/x"})
    d = walkie.DEFAULTS
    for k in ("gate_patterns", "migrations_dir", "migration_commands", "ttl_hours", "enabled",
              "live_minutes", "remote_branches"):
        assert c[k] == d[k], (k, c[k])
    ok = _cfg_from({"gate_patterns": ["x:*"], "ttl_hours": 3, "enabled": False})
    assert ok["gate_patterns"] == ["x:*"] and ok["ttl_hours"] == 3 and ok["enabled"] is False


def test_remote_migration_numbers_are_read_from_a_remote_with_only_main():
    import subprocess
    with tempfile.TemporaryDirectory() as tmp:
        repo, conn = pair(tmp)
        put(repo, "supabase/migrations/0002_a.sql", "")
        git = lambda *a, **k: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t"] + list(a), cwd=repo,
                                             check=True, capture_output=True, text=True, **k).stdout.strip()
        blob = git("hash-object", "-w", "--stdin", input="select 1;")
        inner = git("mktree", input="100644 blob %s\t0030_remote.sql\n" % blob)
        mid = git("mktree", input="040000 tree %s\tmigrations\n" % inner)
        top = git("mktree", input="040000 tree %s\tsupabase\n" % mid)
        git("update-ref", "refs/remotes/origin/main", git("commit-tree", top, "-m", "remote"))
        from runtime import walkie_watch
        assert walkie_watch.reserve_migration(conn, "A", [repo], T) == "0031"
