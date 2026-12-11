---
description: Run the Agentic OS CLI, for example /agentic-os:aos plan "fix the login redirect"
argument-hint: plan|classify|route|claims|queue|audit|skills ... [args]
allowed-tools: ["Bash(${CLAUDE_PLUGIN_ROOT}/bin/aos:*)"]
---

Run this with the Bash tool, then show the user the result in a few lines:

`${CLAUDE_PLUGIN_ROOT}/bin/aos $ARGUMENTS`

Quote the arguments for the shell: the first word is the subcommand, and the task text after
it is one single-quoted argument (write an apostrophe inside it as `'\''`). Run nothing else.

For `plan` or `classify`, summarise the level, risk, workflow, agents and skills. Act on the
plan only if the user also asked for the task to be done.
