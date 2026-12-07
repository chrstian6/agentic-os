---
name: shared/github-workflow
description: Run branches, pull requests, CI, reviews and merges the way a senior engineer does - one PR per batch, never merge red, verify the pushed state, and never leave a PR to go stale.
agents: [orchestrator, builder, repairer, reviewer]
domains: [git, github, delivery]
triggers: [pull request, pr, merge, branch, github, gh, ci, rebase, conflict, review comment, push, stale pr, checks]
dependencies: []
conflicts: []
priority: 7
version: 1.0.0
---

# GitHub workflow

Repo rules win over this file: required reviews, protected branches, who may run git.
Read `CLAUDE.md` and the repo's contributing rules before the first git command.

## One PR per batch

Every PR into the base runs the CI pipeline, so a PR per small change burns a full run each.
Changes go on one batch branch and ship as one PR. Where the repo's rules name a different
branch shape (a `feat/<project>` branch, a per-task branch), the repo wins.

1. The first task that needs git cuts the batch branch from the up-to-date base:
   `git fetch origin && git switch -c batch/<topic> origin/<base>`. Later tasks commit to it
   while it has no PR.
2. Each task is one commit (one concern per commit, not per PR). Push only for a backup, and
   not at all where a push starts CI.
3. **Ship = the owner says so**: now, or as an order for this batch ("do X and Y, then ship").
   The agent never decides on its own that a batch is done. Then: merge the base in, run the
   project's full local gate, open ONE PR, review and merge (below).
4. **Once the PR exists, the batch is closed.** New work cuts a new batch branch from the
   base; never push more commits onto a PR the owner already shipped.
5. **Hotfix** (the base's build, deploy or CI is red, or production errors): branch from
   `origin/<base>`, never from the batch branch, fix only that, one PR now. The owner asking
   for a PR now is the other exception.
6. No owner reachable (unattended run): keep committing, never open the batch PR; report.
   A hotfix still follows step 5.
7. At the end of every turn, report the batch branch and what is on it but not shipped.

One batch branch per checkout. A second session working at the same time uses its own
worktree, never the same checkout. A sliced project is the same rule: slices merge locally
into the project branch, one PR.

## Before new work

1. `gh pr list --author @me --state open` and the local branches - commit to the open batch
   branch if it has no PR; finish or close a stale PR before starting another.
2. `git status` - a dirty tree is someone's work. Do not stash, reset or switch over it.
3. No open batch branch: cut one as above. Resolve the base with
   `gh repo view --json defaultBranchRef --jq .defaultBranchRef.name` when unsure.

## While working

- One concern per commit, so the batch PR reads commit by commit.
- Stage by path (`git add <files>`), never `git add -A` on a tree you did not fully write.
- Commit messages say why, not what. Follow the repo's attribution lines.
- Never force-push a shared branch. On your own branch use `--force-with-lease`, never `--force`.
- Merge the base in when it moves (do not rebase a pushed branch: that needs a force push).
  Resolve each conflict by reading both sides, never by taking one side wholesale.
- Squash merge puts the batch on the base as one commit; reverting one task is then a manual
  edit. Use the repo's merge style anyway.

## Before merge

1. `gh pr checks <n>` - every required check green. Never merge red. Never `--admin` past a
   rule; a failed rule is the guard working.
2. A red check is a lead, not a verdict: open the log (`gh run view <id> --log-failed`),
   find the failing line, rerun once to rule out a flake before changing code.
3. Read every review comment. Fix it or answer why not, then resolve the thread.
4. Required reviews: the author never counts as an independent reviewer.

## Self-approval (agent merges its own PR)

The owner wants PRs merged without waiting on a human. GitHub never lets the author approve
their own PR, and a change reviewed only by its author is never merged. So the agent approves
through independent reviewers, then merges.

1. Dispatch two independent `aos-reviewer` passes in ONE message, each on a different lens
   (correctness plus the change's risk lens: security, data or interface). Give them the
   diff, not your conclusion.
2. Fix every blocking finding, or rebut it with evidence (see False positives in
   `shared/senior-engineer`). A fix that changes code gets one more review pass.
3. Post the outcome on the PR: `gh pr comment <n> --body "<reviewers, lenses, findings, fixed/waived>"`.
4. Once `gh pr checks <n>` is green, merge with `gh pr merge <n> --squash --delete-branch`.
   If a required check is still pending, arm `gh pr merge <n> --auto --squash --delete-branch`
   instead of waiting.
5. Never `--admin`. If a ruleset requires a human review, arm auto-merge, report the PR link,
   and stop.

## After merge

- Delete the branch (`gh pr merge <n> --squash --delete-branch`, or the repo's merge style).
- Verify by reading the result, not the exit code:
  `git fetch origin && git log origin/<base> --oneline -3`, or `gh pr view <n> --json state,mergedAt`.
- A pushed branch is verified with `git ls-remote origin <branch>` against the local SHA.

## Stale PRs

A PR idle more than a day gets one of: merged, rebased and re-reviewed, or closed with a
reason (`gh pr close <n> --comment "<why>"`). Never leave one open without saying why.
Report the PR link and its blocker when work ends with it still open.
