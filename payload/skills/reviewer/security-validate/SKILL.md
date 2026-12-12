---
name: reviewer/security-validate
description: Try to disprove each candidate security finding; keep only those with a reachable path, a real attacker and a proof, at confidence 8/10 or higher.
agents: [reviewer]
domains: [review, security]
triggers: [validate finding, false positive, disprove, security validate, triage findings, verify vulnerability]
dependencies: [shared/evidence]
conflicts: []
priority: 10
version: 1.0.0
---

# Security validate

The second pass. Models asked to find bugs will find them whether the code has any or not
(Cloudflare). Anthropic's `/security-review` and Cloudflare's harness both drop most
candidates in a separate pass whose only job is to refute. This is that pass.

## Stance

You cannot file new findings. You can only keep, downgrade or drop the candidates you are
given. Assume each one is a false positive until its own evidence shows otherwise. Judge
each candidate on its own: do not let a strong one lend weight to a weak one.

## For each candidate

1. **Re-read the code yourself.** Open every `file:line` in the path. Do not trust the
   finder's quotes.
2. **Reachability.** Can the named attacker actually send that input to that entry point?
   Check routing, middleware, auth wrappers, row-level security and callers. One blocking
   check anywhere on the path disproves it.
3. **Existing defence.** Is there validation, an ownership check, escaping or a constraint
   the finder missed, upstream or in the database?
4. **Proof.** Run the proof test if there is one. It must fail on the unmodified code for
   the stated reason, not for a fixture or setup error. A proof that passes, or fails for
   another reason, disproves the finding.
5. **Exclusions.** Drop: DoS, rate limits, resource exhaustion, test-only or docs code, log
   spoofing, regex DoS, hardening with no exploit path, attacker-controls-the-server
   scenarios, framework-escaped output without an unsafe API.
6. **Duplicates.** Merge candidates with the same root cause; keep the clearest one.

## Confidence

Score 1-10. 10: proof test fails on the unmodified code and the path is verified hop by hop.
8: path verified, proof reasoned but not run. 5 or below: plausible but a hop is unverified.
Report only 8 and above. List the rest under "dropped" with the reason in one line, so the
owner can see what was considered.

## Output

```json
{"kept": [{"id": "...", "confidence": 9, "severity": "HIGH|MEDIUM", "why_it_holds": "..."}],
 "dropped": [{"id": "...", "reason": "auth wrapper at app/x/route.ts:12 rejects other users"}]}
```

## Independence

Run as a different dispatch from the finder, ideally on a different model or prompt. A
validator that shares the finder's context inherits its mistakes.
