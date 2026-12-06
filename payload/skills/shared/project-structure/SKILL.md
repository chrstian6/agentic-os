---
name: shared/project-structure
description: Audit and reorganize a project's folder structure to best practice - framework conventions first, a small root, feature folders over type folders, one naming and test convention - moved in small, approved, proven batches with no behaviour change.
agents: [analyst, builder, reviewer]
domains: [project-layout]
triggers: [folder structure, project structure, directory structure, directory layout, folder layout, file layout, repo layout, project layout, codebase layout, repo root, root directory, top-level files, top of the project, feature folders, file organization, folder organization, project files, files by domain, files by feature, files by type, next to the source, next to the code, colocation]
weak_triggers: [organiz, organis, reorganiz, reorganis, restructur, rearrang, consolidat, flatten, standardiz, tidy, declutter, clean up, cleanup, split, colocate, move, arrange, sort, group, disorganized, messy, dumping ground, out of hand, by domain, by type, by feature]
weak_context: [folder, subfolder, directory, directories, dir, dirs, repo, monorepo, codebase, src]
dependencies: [shared/evidence]
conflicts: []
priority: 7
version: 1.0.0
---

# Project structure

## Order of authority

1. The project's own rules (naming, test location, folder rules in its CLAUDE.md or rules files).
2. The framework's conventions, read from the INSTALLED version's docs, not memory. Next.js:
   `node_modules/next/dist/docs/01-app/01-getting-started/02-project-structure.md`
   (route groups `(group)`, private folders `_folder`, colocation inside `app/`).
3. This skill, for everything the first two leave open.

## The standard

- **Small root.** Tool config, the lockfile, `README`, `LICENSE`, the agent files the tools
  read (`CLAUDE.md`, `AGENTS.md`), the files the framework reads from the root (see Never
  move), and any file the project's own rules name at the root. Other notes, handoffs,
  backups and plans go to `docs/` (or the vault). Empty or stray files (a file named
  `exit`, `*.bak`, a nameless `.ts`) are deleted - ask first.
- **Generated output is not source.** Build caches, test reports, coverage, local state:
  gitignored, never committed, never moved into `src`.
- **Feature folders over type folders, once a folder grows.** Past about 30 entries, a
  type folder (`components/`, `lib/`, `utils/`) splits by feature or domain. Code is
  shared only when two or more features use it; one user means it lives with that user.
- **Colocate.** A component, its styles, its test and its helpers sit together. With a
  router that maps folders to URLs, use its private-folder or group convention.
- **One convention each:** file naming, test location (`__tests__/` next to code, or one
  top-level `tests/`), and import style (alias vs relative). Take the existing majority;
  never add a second.
- **Depth.** Two to four levels under the source root. A folder with one file is a smell;
  a folder named `misc`, `helpers2` or `new` is a defect.
- **Scripts and docs grouped by purpose** (`scripts/db/`, `scripts/ci/`; `docs/decisions/`),
  not one flat bin.

## Never move (without a separate owner decision)

- Files the framework finds by location. Next.js: `app/`, `pages/`, `public/`, `src/`,
  `proxy.ts` / `middleware.ts`, `instrumentation.ts`, `next.config.*`, `next-env.d.ts`.
  Moving one out of place disables it silently, with no build error.
- Route segments: a folder under `app/` is a URL. Only `(group)` and `_private` folders
  move without changing URLs. Assets under `public/` are URLs too.
- Migrations (`supabase/migrations/`, `migrations/`, `prisma/migrations/`): runners apply
  them by filename and record the name in a ledger. A rename re-applies or drifts.
- CI and tool entry points: `.github/workflows/`, `.husky/`, config files tools look up
  by name.
- Paths the project's rules name as fixed.

## Audit (analyst, reviewer)

Read only. Report, do not move.

1. Inventory, from tracked files only (gitignored folders like `node_modules/` distort counts):
   - root: `git ls-files | awk -F/ 'NF==1'`
   - files per top-level folder (size only): `git ls-files | awk -F/ 'NF>1{print $1}' | sort | uniq -c | sort -rn`
   - direct entries in one folder (the 30-entry rule): `git ls-files "<dir>/" | sed "s|^<dir>/||" | cut -d/ -f1 | sort -u | wc -l` (any depth)
   - tracked generated files (no output means clean; grep exits 1):
     `git ls-files | grep -E '(^|/)(coverage|test-results|playwright-report)/|\.tsbuildinfo$|\.log$'`
   - local files git does not ignore: `git status --porcelain --ignored=no | grep '^??'`
2. Read the framework docs and the project's rules (authority 1-2).
3. Findings table: path, problem, rule broken, proposed fix, risk (what references it).
   Rank by value / risk. Mark any fix that needs an owner decision.

## Reorganize (builder)

Only after the owner approves the plan table (old path -> new path -> reason). The
orchestrator checks open branches that touch the moved paths before approving a batch
(builders run no git).

1. Before each move, find every reference: imports, config (`tsconfig` paths, test
   globs, CI workflows, `package.json` scripts), docs and rule files that name the path,
   and paths built from pieces (`path.join('components', 'X.tsx')`) - search the file name too.
2. Move one area per batch with plain `mv` (builders do not run git; git detects renames).
3. Update every live reference found in step 1. Then search for the old path again: zero
   hits outside history (decision notes, changelogs, migration comments stay as written).
4. Change nothing else in a move batch: no rename beyond the plan, no refactor, no
   behaviour change. A move and an edit in one diff hide each other.
5. Case-only renames (`Foo.tsx` -> `foo.tsx`) pass locally on a case-insensitive disk
   (macOS, Windows) and fail on Linux CI: with `core.ignorecase`, git does not record a
   plain `mv`, even through a temporary name. Builders never do them. The orchestrator runs
   `git mv` and confirms the new case with `git ls-files`.
6. Stop and report if a move touches a path in Never move.

## Proof

Per batch: the before/after tree of the moved area; typecheck, lint, build and tests with
their exit codes; the old-path search returning nothing. A move is not done on "imports
updated" - it is done when the build and the suite run green after it. Where the project
limits builders to a light check (for example a `gate:edit` tier), the builder runs that
and the project's verifier runs the build and the suite.

## Reject on sight

A `utils/` or `shared/` dump with single-use code · two test conventions · generated files
in git · notes and backups at the root that no project rule names · a reorganization mixed with feature work · a
move plan with no reference search.
