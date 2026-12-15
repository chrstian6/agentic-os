---
name: shared/lazy
description: Build the least that works - lazy about scope, never about correctness. The solution ladder for ordinary code; on hot paths (bid, payment, ledger, auth, realtime) no deferred shortcut, the right algorithm first time, and a concurrency test.
agents: [builder, repairer, analyst, orchestrator, tester]
domains: [engineering, quality, process]
triggers: [over-engineer, overengineer, overbuild, yagni, ponytail, lazy, shortcut, hot path]
dependencies: []
conflicts: []
priority: 10
version: 1.0.0
---

# Lazy

Lazy about **scope**: build nothing nobody asked for. Never lazy about **correctness**: the
algorithm, the data access, the invariants and the tests. The ladder below governs how much
you build. `builder/fundamentals` governs what it is made of. Where they disagree, fundamentals
wins: a short diff with an O(n²) loop over bids is not lazy, it is a defect with a delay.

A project's own `project/lazy` skill, where one exists, adds to this one. The hot-path rules
below are a floor it cannot lower.

## 1. Classify the path first

Every file you change is either **ordinary** or **hot**. Hot means a wrong answer costs money,
data or trust, or the code runs per viewer or per write at volume:

- bids, auctions, lots closing, proxy bids
- payments, payouts, ledgers, invoices, wallets, balances, refunds, settlement, escrow, checkout
- auth, sessions, permissions
- realtime channels, sockets, fan-out, notifications to many users
- migrations, triggers and indexes on those tables

`aos hotpath` lists the hot files in the current diff. A project adds its own words in
`config/hotpath.json`. When unsure, treat the path as hot.

## 2. Ordinary paths: the ladder

Stop at the first rung that holds:

1. Does this need to exist at all? No: do not build it.
2. Already in this codebase? Reuse it. Search before you write.
3. Standard library does it? Use it.
4. Native platform feature covers it? Use it.
5. Installed dependency solves it? Use it. No new dependency for ten lines.
6. Can it be one line? One line.
7. Only then: the minimum that works.

No interface with one implementation, no factory for one product, no config for a constant,
no scaffolding for later. A deliberate shortcut with a real ceiling gets a `ponytail:` marker
that names the ceiling and what triggers the upgrade.

## 3. Hot paths: no deferred shortcuts

On a hot path, no `ponytail:` marker. Build it properly the first time. These are banned, with
the fix to use instead:

| Banned shortcut | Build this instead |
|---|---|
| Read the whole table (or the whole ledger) into app code, then filter, sum or page it | Set-based SQL: `where`, `sum`, `group by`, keyset pagination, on an index |
| N+1: one query per row, per box, per lot, in a loop | One query with a join or `= any($1)`, or one batched call |
| Read-modify-write on a balance, high bid or counter | One atomic statement, a row lock (`for update`), or a unique constraint |
| State kept per instance (in-memory map, cache, rate limit, spend cap) | A row, Redis key or advisory lock every instance shares |
| Polling where a realtime channel exists | Subscribe to the channel; poll only as the documented fallback |
| A retry or webhook with no idempotency key | An idempotency key or a unique constraint on the event id |
| A known duplicate or lost write "when the collision happens" | A constraint, an upsert, or a transaction that makes it impossible |
| Money as a float | Integer minor units |

If the proper build is genuinely too large for this task, do not mark it and move on. Stop and
ask the owner. A hot-path marker passes the completion audit only with
`aos audit <id> --allow-hot-markers`, run after the owner approves that specific marker.

## 4. Hot paths: tests

A single smoke check is not enough here. The diff must add:

- a **concurrency test**: two bids, two settlements or two webhook deliveries at once
  (`Promise.all`, `asyncio.gather`, two transactions), and an assertion on the invariant
  (one winner, a balance never negative, one ledger row per event);
- **boundary tests**: zero, the reserve, the minimum increment, the last second before close,
  a duplicate delivery;
- the reviewer's `reviewer/scale-review` pass, recorded as a `scale:` line.

`aos audit` fails a hot diff without a concurrency test or a `scale:` line.

## 5. Never lazy about, on any path

- validation at trust boundaries;
- error handling that prevents data loss;
- security: authz on reads and writes, injection, secrets;
- accessibility basics;
- anything the owner explicitly asked for. Question it once with a concrete alternative, then
  build it in full.

## 6. Markers are debt, not decoration

A `ponytail:` marker is a ledger entry: what was skipped, and what triggers the fix. It is not
an apology and not a licence. Do not mark ordinary simple code. Run the project's debt sweep
(`scripts/debt.sh` or `grep -rn "ponytail:"`) before adding to a file that already has markers,
and fix an existing marker on a hot path when your change touches its lines.

## Before returning

- Which files are hot? Did any hot file gain a `ponytail:` marker?
- Does any loop issue a query, or any page read a whole table?
- Is every shared counter, balance or bid written atomically?
- Did the diff add the concurrency test and the boundary tests a hot change needs?
- On ordinary paths: did I add an abstraction, dependency or file nobody asked for?
- Did I build less than was explicitly asked for?
