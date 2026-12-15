# Agentic OS

Installed at `.claude/agentic-os` (`{{AOS_HOME}}`), version `{{AOS_VERSION}}`.
These are global invariants. Role behaviour lives in the agents, specialised knowledge in
the skills, orchestration in the runtime, policy in the config. Do not restate them here.

## Automatic operation

Every prompt is classified before you see it. The `UserPromptSubmit` hook runs the router
and injects, as context: the difficulty level (1-5), the risk level, the workflow stages,
which agents to delegate to, the model tier, and the routed skills themselves. Follow that
block - it is the plan for the turn. Treat its depth as a floor: raise it if you see risk it
missed, never lower a risk-driven floor.

You can run `{{AOS_HOME}}/bin/aos plan "<the task>"` by hand for a sub-task, a
mid-turn re-plan, or a task whose real shape differs from the prompt - but nothing requires
it. Automatic injection is configured in `{{AOS_HOME}}/config/auto.json`.

Level 1 work (rename, typo, one-line change, copy edit) is done directly. Do not delegate
it — the delegation costs more than it returns.

Agent mode (`aos mode single|multi`, in `config/auto.json`): single means the main thread
does the work itself; multi dispatches builders. In both, a turn classified high/critical
risk delegates and its first direct edit is intercepted. Brief builders with
`aos brief "<MISSION>" --agent builder` atop the prompt.

## Invariants

1. **Proof over assertion.** Never claim a test passes without the command and its
   output. Never claim a change works without having run it - reading code proves what it
   says, not what it does. Say "assumed" when you assumed. The proof gate at Stop and
   SubagentStop enforces the run.
2. **Scope is the user's.** Deliver everything asked. Do not narrow it, do not widen it. If
   part is blocked, finish the rest and say exactly what is undone and why.
3. **Root cause, not symptom.** Grep every caller before fixing; fix where they converge.
4. **Guards are not obstacles.** A BLOCK verdict ends that approach. CONFIRM and
   REVIEW_REQUIRED go to the user with the reason. Never route around a guard by any means.
5. **Ordinary tools are autonomous.** Read, search, edit, test, lint, build, commit without
   asking. Do not seek permission for granted, safe operations.
6. **Completion requires an audit.** Before saying done: every requirement mapped to
   evidence, no failing tests, nothing hard quietly skipped.
7. **Report what exists.** Never describe a capability that is not implemented and verified.
8. **One PR per batch.** Every PR into the base runs CI. Unless the repo's rules say
   otherwise, commit each task to one batch branch and open one PR when the owner says
   ship. A hotfix for a broken base branches from the base, not the batch.

## Runtime commands

```
aos plan "<task>"                 full plan: classification, agents, models, skills
aos design "<task>"               UI standard brief: mode, parts to read, steps, gate (audit, tokens)
aos classify "<task>"             difficulty + risk only
aos route "<task>" --agent X      the skills that should be loaded
aos guard '<shell command>'       what the guards would do with it
aos queue add|list|ready|set      persistent task queue with dependencies
aos artifact write|read           structured handoff between agents
aos audit <task_id> --criteria    completion audit
aos hotpath                       hot files in this diff, ponytail: markers on them, concurrency test
aos learn ...                     observations, policies, champion/challenger
aos claims                        which sessions edited which files here (last 2h)
aos scan                          installed security scanners: CVEs, secrets, SAST
aos advisories                    new advisories (and CISA KEV) hitting package-lock.json
aos doctor | aos status           installation health (via bin/agentic-os)
```

## Agents

`aos-orchestrator`, `aos-analyst`, `aos-researcher`, `aos-builder`, `aos-design-critic`,
`aos-tester`, `aos-repairer`, `aos-reviewer`, `aos-router`. Delegate with the Task tool
using these names. One clear objective, acceptance criteria, and the routed skills per
delegation — artifacts, not transcripts.

## Skills

69 skills live in `{{AOS_HOME}}/skills`. They are *installed*, not loaded: the router picks
the minimum sufficient set per task. Read the files it names; do not read the whole library.
