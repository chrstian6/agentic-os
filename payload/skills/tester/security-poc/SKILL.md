---
name: tester/security-poc
description: Prove or disprove a suspected vulnerability with a minimal test that fails on the unmodified code - the evidence a security finding needs before it is filed.
agents: [tester, repairer]
domains: [security, testing]
triggers: [proof of concept, poc, prove vulnerability, security test, failing test for vulnerability, regression test for security fix, security hunt]
dependencies: [tester/test-design]
conflicts: []
priority: 9
version: 1.0.0
---

# Security proof test

Cloudflare's harness requires a test that runs against the unmodified code for every
finding; Firefox maintainers trusted reports that came with a minimal test case. A finding
without one is a guess.

## The test

1. **Assert the safe behaviour**, not the exploit: "user B reading user A's invoice gets
   403 / an empty result / an error". The test fails while the bug exists and passes once it
   is fixed, so it doubles as the regression test.
2. **Use the real boundary.** Call the route, action, RPC or policy the attacker would
   call, with the attacker's identity (a second test user, the anon role, a webhook without
   a valid signature). Mocking away the auth check proves nothing.
3. **Minimal.** One actor, one request, one assertion. No exploit chain, no payload beyond
   what shows the boundary is crossed.
4. **Run it on the unmodified code.** Record the command, exit code and the failing
   assertion line. It must fail for the stated reason. A failure from setup, fixtures or a
   missing env var is not a proof: fix the test or report it as unproven.
5. **Negative control.** Run the same test with the legitimate actor (the owner, the admin).
   It must pass. A test that fails for everyone proves a broken test, not a vulnerability.

## Do not

- Write a working exploit against a real or shared environment. Local test databases and
  fixtures only; never production, never another person's account.
- Exfiltrate real data in a test, print secrets, or commit a real token as a fixture.
- Leave the test in the repo unless the fix lands with it; a red test on the base branch
  is a published vulnerability. Hand it over as an artifact until the fix is ready.

## Output

```json
{"finding": "...", "test": "path::name", "command": "...",
 "unmodified": {"exit": 1, "assertion": "expected 403, got 200"},
 "legit_actor": {"exit": 0}, "verdict": "proven|disproven|unproven"}
```
