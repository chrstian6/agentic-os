---
name: builder/fundamentals
description: Work like an engineer with 30 years behind them - name the problem's shape, pick the algorithm and data structure that shape calls for, size complexity to the real n, record the trade-off, and refuse to over-build.
agents: [builder, repairer]
domains: [engineering, performance, quality]
triggers: [algorithm, complexity, big-o, data structure, dedupe, deduplicate, duplicates, top 10, top-k, top n, most bid, ranking, run order, its dependencies, dependency order, cycle, intervals, overlap, overlapping, shortest path, million, large dataset, at scale, n+1, idempotent, race condition, concurrency]
dependencies: []
conflicts: []
priority: 9
version: 1.0.0
---

# Fundamentals

Build everything the task needs properly, and nothing it does not need. §4 guards the second
half; the rest of this skill is the first.
An experienced engineer is not the one who knows the most patterns. It is the one who
recognises the problem's shape in the first minute and reaches for the boring, correct tool.

## 1. Name the shape before writing a line

Say in one line what the problem is underneath the feature words. Then take the matching tool:

| Shape | Reach for | Not |
|---|---|---|
| Lookup, membership, dedupe, join two lists | hash map or set, O(n) | nested loops, O(n²) |
| Search in sorted data, "first time X holds" | binary search, O(log n) | a scan |
| Top-k, "the N largest" | heap of size k, O(n log k), or the database `order by ... limit k` | sort everything, O(n log n) |
| Ranges, bookings, overlaps | sort by start, then one sweep | compare every pair |
| Run things after their dependencies, detect a cycle | topological sort (Kahn) | repeated passes until it settles |
| Fewest hops | BFS; weighted edges: Dijkstra (non-negative weights only; a negative edge needs Bellman-Ford) | DFS and hope |
| Counting, grouping, running totals | single pass with a map or accumulator | re-scanning per item |
| Data bigger than memory, a feed, a log | single pass, bounded memory, streaming | load it all |
| Paging a list that grows or changes | keyset pagination (`where (created_at, id) < ($1, $2) order by created_at desc, id desc limit n`) on an index | `offset`, which scans every skipped row and shifts when rows are added |
| Filter, sort, page, aggregate stored rows | do it in the database: set-based SQL, an index, a `limit` | fetch rows and loop in app code |
| Retries, duplicate delivery, double clicks | idempotency key or a unique constraint | "it should only run once" |
| Shared counter or balance under concurrency | one atomic statement, a row lock, or a transaction | read, add, write back |
| Parsing a real grammar (URLs, dates, CSV, HTML) | the platform's parser, then an installed library | a hand-written regex |

If the shape is not on the table, write it down and pick from first principles. Never pick
the structure because it is interesting.

## 2. Size complexity to the real n

- Estimate n from the data, not the demo: rows per table today and in a year, items per user,
  requests per second. Write the number down and label it: "measured" when you queried or
  counted it, "estimated" when you did not. Never present an estimate as a measurement.
- Then apply big-O to that real n. O(n²) over 50 settings is correct and simple. The same loop
  over orders, bids or users is a defect that ships quietly and pages someone later.
- Count round trips as well as steps: one query in a loop of 200 is 200 network calls.
- Memory is a cost too: holding every row to sort it can be worse than the slower query.

## 3. Fundamentals that do not change

- **Invariants:** name what must always be true (a balance never negative, one winner per lot)
  and enforce it where it cannot be bypassed: a constraint, a transaction, one function.
- **Boundaries:** empty input, one item, the maximum, duplicates, unicode, time zones, money
  in integer minor units, never floats.
- **Failure:** timeouts, partial writes, a retry that runs twice, a dependency that is down.
  Decide what happens, or say it is out of scope.
- **State:** fewer places that hold the same fact. A cache is a second copy; it needs a rule
  for when it is invalidated and how stale a user may see it.
- **Concurrency:** two requests at once is the normal case, not the edge case.

## 4. Do not over-build

These are the tells. Each one needs a reason you can state, or it goes:

- an interface or base class with one implementation;
- a factory, registry or plugin system for one product;
- a config option for a value that never changes;
- a cache with no invalidation rule, or one added before a measurement;
- a new dependency for what 10 lines or the standard library already do;
- a generic helper written for the first use case, not the second;
- concurrency, queues or workers for work that finishes in milliseconds.

Not over-building is never a reason to under-build. The right algorithm, set-based SQL, an
index, a lock, an idempotency key and the tests are the job, not extras. A real limit you
accept (a cap, a scan over a small n) goes in the hand-back as a `tradeoffs` line and in the
project's task list. Do not leave a `ponytail:` or TODO comment as the record: comments are
not a queue, and nobody harvests them. On a hot path (§7) there is no accepted limit.

## 5. Record the trade-off

Every non-trivial choice gets one line in the hand-back, in this form. A choice is non-trivial
when a reasonable engineer could have picked differently. A rename, a copy edit or a one-line
fix has none: leave the list empty rather than write a filler line.

> Chose X over Y because Z; cost: what X gives up.

Example: "Chose a hash set over sorting because n is about 1M (estimated from the import
spec) and order is not needed; cost: memory grows with n during the import." State the cost in
words when you have no measurement; never invent a figure. If you cannot name the cost at
all, you have not weighed it.

## 6. Detect bugs

Finding the bug before the reviewer does is part of the job, not the tester's job alone.

**Read your own diff as a hostile reviewer** before the hand-back. For every changed line, ask
what input breaks it. Then check the classes that cause most production bugs:

- **Boundaries:** off-by-one in loops, slices and ranges; inclusive vs exclusive ends; empty
  list, one item, the maximum.
- **Missing values:** null, undefined, an empty string, a missing key, a row that was deleted.
- **Async:** a promise not awaited, `forEach` with an async callback, an unhandled rejection,
  work that runs after the response was sent.
- **Shared state:** a race between two requests, read-modify-write, a mutated argument or
  module-level object, a stale closure or cache.
- **Errors:** a `catch` that swallows the error, a fallback that hides a failure, a retry with
  no limit.
- **Data:** money as a float, a time zone or DST shift, string vs number comparison, a sort
  without a comparator, unicode length and case.
- **Trust:** user input reaching SQL, HTML, a shell, a path or a redirect unvalidated; an
  authorization check missing on the read path.

**Trace the callers:** grep every caller of what you changed and confirm each still gets what
it expects (types, nulls, order, errors). A change that is correct alone can break a caller.

**Prove each suspicion:** write the input that would break it as a test and run it. A
suspicion you did not run is a question, not a finding. Keep the test only if it guards
the change or a real bug; delete throwaway probes before the hand-back.

**Out-of-scope bugs:** a bug you find outside your task goes in `bugs_found` with file:line and
the input that triggers it. Report it; do not fix it in this diff unless the task needs it.

## 7. Hot paths

A hot path is code where a wrong answer costs money, data or trust, or code that runs per
viewer or per write at volume:

- bids, auctions, lots closing, proxy bids;
- payments, payouts, ledgers, invoices, wallets, balances, refunds, settlement, escrow, checkout;
- auth, sessions, permissions;
- realtime channels, sockets, fan-out, notifications to many users;
- migrations, triggers and indexes on those tables.

`aos hotpath` lists the hot files in the current diff. A project adds its own words in
`config/hotpath.json`. When unsure, treat the path as hot.

On a hot path, build it right the first time. These shortcuts are defects, with the fix:

| Shortcut | Build this instead |
|---|---|
| Read the whole table (or the whole ledger) into app code, then filter, sum or page it | Set-based SQL: `where`, `sum`, `group by`, keyset pagination, on an index |
| N+1: one query per row, per box, per lot, in a loop | One query with a join or `= any($1)`, or one batched call |
| Read-modify-write on a balance, high bid or counter | One atomic statement, a row lock (`for update`), or a unique constraint |
| State kept per instance (in-memory map, cache, rate limit, spend cap) | A row, Redis key or advisory lock every instance shares |
| Polling where a realtime channel exists | Subscribe to the channel; poll only as the documented fallback |
| A retry or webhook with no idempotency key | An idempotency key or a unique constraint on the event id |
| A known duplicate or lost write "when the collision happens" | A constraint, an upsert, or a transaction that makes it impossible |
| Money as a float | Integer minor units |

If the right build is too large for the task, stop and ask the owner. Do not ship the shortcut
with a comment. `aos audit` fails a new `ponytail:` marker on a hot file unless the owner
approved it (`--allow-hot-markers`).

A hot change also adds:

- a **concurrency test**: the same write twice at once (`Promise.all`, `asyncio.gather`, two
  transactions), asserting the invariant: one winner, a balance never negative, one ledger row
  per event, one charge per idempotency key;
- **boundary tests**: zero, the reserve, the minimum increment, the last second before close,
  a duplicate delivery;
- the reviewer's `reviewer/scale-review` pass, recorded as a `scale:` line.

`aos audit` fails a hot diff without a concurrency test or a `scale:` line.
