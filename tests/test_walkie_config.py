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
