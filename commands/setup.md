---
description: Set up Agentic OS with four quick questions (where, agent mode, models, memory)
allowed-tools: ["AskUserQuestion", "Read", "Bash(git rev-parse --show-toplevel)", "Bash(${CLAUDE_PLUGIN_ROOT}/bin/agentic-os setup:*)"]
---

Set up Agentic OS for the user. Do not edit any file yourself.

1. Find the project root: run `git rev-parse --show-toplevel`; if it fails, use the current
   folder. If `<root>/.claude/agentic-os/config/auto.json` exists, Read it and
   `models.json`: the current `agent_mode` and builder model are the recommended options
   below, so a re-run never changes a setting by surprise.

2. Ask these four questions in ONE AskUserQuestion call. Put the recommended option first.
   - "Where" — "This project" (the root from step 1) / "Every project" (the home folder)
     / "Only the /aos command" (install nothing).
   - "Agent mode" — "Single" (the main session does the work; default) / "Multi" (it
     sends builder agents).
   - "Models" — "Cost" (builders on Sonnet, review on Opus; default) / "Quality"
     (builders and review on Opus).
   - "Memory" — "Skip" (default) / "Obsidian vault".

3. If the answer was "Obsidian vault", ask in plain text for the vault's absolute path,
   and on the same message for this project's folder name inside it (may be left blank).
   Wait for the reply. A blank folder means leave `--vault-folder` out.

4. For "Only the /aos command", say `/agentic-os:aos` already works and stop. Otherwise
   run this once, with every path absolute (never `~`, except as the whole "Every project" path) and single-quoted:

   `${CLAUDE_PLUGIN_ROOT}/bin/agentic-os setup --project '<path>' --mode single|multi --models cost|quality [--vault '<vault>' [--vault-folder '<folder>']]`

   `<path>` is the root from step 1 for "This project", and `'~'` for "Every project"
   (the installer expands it). Leave `--vault` out for "Skip".

5. Show the user the command's last lines, including NEXT. If it fails, show the error
   and stop: do not retry another way.
