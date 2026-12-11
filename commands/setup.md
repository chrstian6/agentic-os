---
description: Set up Agentic OS with four quick questions (where, agent mode, models, memory)
allowed-tools: ["AskUserQuestion", "Bash(${CLAUDE_PLUGIN_ROOT}/bin/agentic-os setup:*)"]
---

Set up Agentic OS for the user. Ask the four questions in ONE AskUserQuestion call, then
run one command. Do not edit any file yourself.

1. **Where** (header "Where"): "This project" (recommended: the current project root,
   which is the git top level if there is one) / "Every project" (global, the home folder)
   / "Only the /aos command" (install nothing).
2. **Agent mode** (header "Agent mode"): "Single" (recommended: the main session does
   the work) / "Multi" (the main session sends builder agents).
3. **Models** (header "Models"): "Cost" (recommended: builders on Sonnet, review on Opus)
   / "Quality" (builders and review on Opus).
4. **Memory** (header "Memory"): "Skip" (recommended) / "Obsidian vault" (then ask for
   the vault's absolute path and, optionally, this project's folder name in it).

If the user picks "Only the /aos command", tell them `/agentic-os:aos` already works and
stop. Otherwise run, with every path single-quoted:

`${CLAUDE_PLUGIN_ROOT}/bin/agentic-os setup --project '<path>' --mode single|multi --models cost|quality [--vault '<vault path>' --vault-folder '<folder>']`

`<path>` is the project root for "This project" and the home folder for "Every project".
Leave out `--vault` for "Skip". Show the user the command's last lines, including NEXT.
If it fails, show the error and stop; do not retry another way.
