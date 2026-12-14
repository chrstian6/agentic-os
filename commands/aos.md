---
description: Run the Agentic OS CLI, for example /agentic-os:aos plan "fix the login redirect"
argument-hint: plan|design|classify|route|claims|queue|audit|skills ... [args]
allowed-tools: ["Bash(${CLAUDE_PLUGIN_ROOT}/bin/aos:*)"]
---

Run this with the Bash tool, then show the user the result in a few lines:

`${CLAUDE_PLUGIN_ROOT}/bin/aos $ARGUMENTS`

Quote for the shell: keep the subcommand, `--flags`, their values and IDs as separate words,
and put every free-text value (the task, a `--criteria` or `--body` value) in single quotes (write an apostrophe inside it as `'\''`).
Example: `route 'fix the user'\''s login' --agent builder`. Run nothing else.

For `plan` or `classify`, summarise the level, risk, workflow, agents and skills. Act on the
plan only if the user also asked for the task to be done.

For `design`, summarise the mode, references, the parts to read and the gate. Before building
or auditing UI, Read every file listed under `read`, follow `DESIGN.md`, and end with the
scorecard line. `design audit` changes no file.
