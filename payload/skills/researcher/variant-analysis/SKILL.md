---
name: researcher/variant-analysis
description: From a known bug, fix or advisory, find its siblings - the same mistake elsewhere in the code that the fix did not reach.
agents: [researcher, reviewer, analyst]
domains: [security, research]
triggers: [variant analysis, sibling bug, same bug elsewhere, similar vulnerability, zero-day, zero day, advisory, cve, regression of a fix]
dependencies: [shared/evidence]
conflicts: []
priority: 9
version: 1.0.0
---

# Variant analysis

A fixed bug is a map to unfixed ones. Anthropic's zero-day work found bugs by reading past
fixes and commit history, then searching for the same pattern the fix missed. This is the
cheapest zero-day hunt an app team can run on its own code.

## Inputs

One of: a security commit in this repo, a new advisory for a dependency (`aos advisories`),
a finding from `reviewer/security-review`, or a bug class from `analyst/threat-model`.

## Steps

1. **State the root cause in one line**, abstracted from the instance: "the RPC trusts the
   caller-supplied seller_id instead of auth.uid()", not "bug in update_lot".
2. **Name the shape.** What the code looks like when the mistake is present: a function
   call, a missing argument, a query without a predicate, a verb the guard does not cover.
3. **Enumerate every candidate site**, not a sample:
   - every caller of the same function or sink;
   - every sibling built from the same template or copied from the same ancestor (a later
     predicate does not reach a copy);
   - for a guarded table or function, every write site by DML verb: insert, update,
     delete, upsert, and `security definer` functions that write it;
   - every migration or version that redefines the same function (the highest-numbered
     one is the live one).
   Use exact search (`grep -rn`, the codebase graph if present), and give the command.
4. **Check each site** against the root cause: present, absent (with the defence that
   stops it), or unclear. No site is skipped silently.
5. **Positive control.** Your search must find the original, known instance. If it does
   not, the search is broken; fix it before trusting its other results.
6. **Hand candidates to `reviewer/security-review`'s evidence gate** and then to
   `reviewer/security-validate`. Variant analysis proposes; it does not file.

## For dependency advisories

Read the advisory and its fix commit. Decide whether this repo calls the vulnerable code
path at all (import, function, option). A vulnerable version that is never reached is
"present, not reachable": still upgrade, lower priority, say why.

## Output

A table: site (`file:line`), status (present / absent / unclear), why, plus the search
commands run and the positive-control result.
