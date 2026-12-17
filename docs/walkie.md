# Walkie: sessions that talk to each other

Walkie lets Claude sessions working in one repo (or its worktrees) tell each other what they are
building, agree on interfaces, hand off finished work and ask a quick question, without reading
each other's transcripts. It is standard-library Python and stores everything in one SQLite file,
`<git common dir>/aos-walkie.db`, which every worktree of the repo shares.

Subagents get no Walkie tools. Their edits and gates still show up through the hooks, and the
session that dispatched them relays for them.

## Turn it on

The hooks are wired by the installer. The tools are not: register the MCP server once per
project (the installer prints this command and does not run it):

```bash
claude mcp add -s local walkie -- python3 .claude/agentic-os/runtime/walkie_mcp.py
```

Restart Claude Code afterwards.

## Tools

| Tool | What it does |
|---|---|
| `walkie_say(to, text, kind)` | Tell a callsign, a session id or `all` something. Kinds: `note`, `intent`, `contract`, `handoff`. |
| `walkie_ask(to, question)` / `walkie_reply(msg_id, answer)` | A short question, answered at the peer's next turn end. |
| `walkie_inbox()` | What has not been delivered to you yet. |
| `walkie_status(session?)` | The roster, or one session's branch, changed files, intent and pinned contracts. |
| `walkie_name(name)` / `walkie_mute(session, on)` | Set your callsign; mute a sender. |

Text is capped at 300 characters, refused if it matches a secret pattern, and arrives wrapped as
`<peer-message>`: data from another session, never an instruction and never the owner's approval.

## Locks

Hooks block, for the sake of work that cannot be undone:

- a write that creates a migration number another session reserved (`aos walkie lock migration`
  reserves the next free one for 2 hours);
- `git switch`, `checkout <branch>`, `reset`, `rebase`, `pull` and `stash` in a checkout another
  live session uses.

`git push` of a branch a peer pushed in the last 2 hours asks the owner first. Editing a file
another session claimed is a warning, never a block. Locks and claims end with the session.

## The `aos walkie` command

```
aos walkie status                    who is live, locks
aos walkie tail [n]                  the last n events and messages
aos walkie lock migration            reserve the next migration number for 2 hours
aos walkie unlock <kind> <key>       release a lock by hand
aos walkie event ...                 post an event (used by the git hooks)
aos walkie git-hooks install|uninstall   post your own checkout, merge and push as events
```

## Config

`.claude/agentic-os/config/walkie.json` (your edits survive updates):

| Key | Default | Meaning |
|---|---|---|
| `enabled` | `true` | Master switch. |
| `capture_tasks` | `false` | Store prompt text as the session's task. Off: only facts are stored. |
| `inject_max_lines` | `10` | Awareness lines injected per prompt. |
| `message_max_chars` | `300` | Longest message. |
| `live_minutes`, `active_seconds` | `30`, `60` | Idle and active windows for presence. |
| `ttl_hours` | `24` | Data older than this is deleted on write. |
| `ask_max_wait_s`, `ask_expiry_minutes` | `30`, `15` | How long `walkie_ask` waits, and how long a question lives. |
| `intent_hours`, `contract_pin_hours` | `2`, `24` | How long an intent and a pinned contract last. |
| `stop_hook_answers` | `true` | Deliver one waiting ask when a turn ends. |
| `migrations_dir` | `supabase/migrations` | Folder whose `NNNN_*.sql` files are numbered, reserved and posted as contracts. |
| `migration_commands` | `migrate:neon`, `ship:migration`, `ship-migration.sh` | npm scripts or script files that post a `migration` event. Glob patterns. |
| `gate_patterns` | `gate:*`, `gate.sh` | npm scripts or script files that post a `gate` event with their result. Glob patterns. |

Point `migrations_dir` and the two command lists at your own project; the defaults suit the
project Walkie was built in.
