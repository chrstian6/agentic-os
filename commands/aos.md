---
description: Run the Agentic OS CLI, for example /agentic-os:aos plan "fix the login redirect"
argument-hint: plan|classify|route|claims|queue|audit|status ... [args]
allowed-tools: ["Bash(${CLAUDE_PLUGIN_ROOT}/bin/aos:*)"]
---

Output of `aos $ARGUMENTS`:

!`${CLAUDE_PLUGIN_ROOT}/bin/aos $ARGUMENTS`

Show the user the result in a few lines. For `plan`, follow it for the task: the level, risk, workflow, agents and the skills it names. Do not run anything else unless the user asks.
