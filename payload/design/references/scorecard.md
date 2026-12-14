# Scorecard — the gate before every handoff (and the output of `aos design audit "<path>"`)

## 1. Visual hierarchy (0–10; 2 points each)

| Criterion | 0 | 1 | 2 |
|---|---|---|---|
| Single focal point | none | competing | one block is the largest or the only accent, and you can name it in one sentence |
| Size contrast | flat | 2 steps | ≥ 3 steps, title ≥ 1.6× body |
| Weight & opacity discipline | bold everywhere | mixed | ≤ 600, opacity ramp for secondary |
| Spacing rhythm | random | mostly on grid | 8pt grid, related items closer |
| Color restraint | many accents | primary overused | primary on ≤ 1 action, semantic colors only for status |

Pass = **≥ 8/10**.

## 2. Never list
Go through `never.md` section by section and count hits. Pass = **0**.

## 3. Laws
Mark each law in `laws.md` ✓ or name the failing check. Pass = **0 failures**.

## 4. Motion
Check every animation against the principles table in `motion.md`. Pass = **0 violations**.

## 5. Consistency
- [ ] Existing components and tokens reused; no duplicate patterns
- [ ] Same actions in the same places on every page
- [ ] Same terms for the same things on every screen
- [ ] Shared app or site shell used

## 6. Layout, Tables, States (System mode)
- [ ] Layout: page anatomy in `layout.md` order; a dashboard has one lead block; planned at the `layout.md` widths, checked in a browser at 375 and 1280
- [ ] Tables: `tables.md` density, alignment, one line per cell except the lead, one visible row action, toolbar outside the card
- [ ] States: every view in `states.md` designed (loading skeleton, empty, filtered empty, error, partial, no permission)
- [ ] Heuristics: Nielsen's 10 and Gestalt in `laws.md` pass

## 7. Sanity checks
- [ ] Mode (Public / System) declared and respected
- [ ] The project's one icon set only (default Lucide outline, stroke 1.5)
- [ ] Tokens only; no hard-coded hex or rgb
- [ ] Hover (pointer only), press, focus and disabled states on every interactive element
- [ ] Loading, empty, error and success states for every async view
- [ ] Typography: fluid headings, middle truncation for IDs, curly punctuation, caps acronyms, clamped tiles
- [ ] Light and dark both render, contrast passes in both
- [ ] `prefers-reduced-motion` honored
- [ ] Keyboard: tab order, visible focus, Esc closes overlays, shortcut UI instant
- [ ] Realistic data, no lorem; no redundant text

## Output format
```
Mode: System | Hierarchy: 8.5/10 (focal 2, size 2, weight 2, spacing 1.5, color 1) | Never-list: 0 | Laws failed: none | Motion: pass | Consistency: pass | Layout/Tables/States: pass
Fixes applied: moved Export into ⋯ menu (Hick); tab switch made instant (frequent UI); invoice IDs middle-truncated
```
For `audit`, list the failures as a prioritized fix list (highest user impact first) instead of "Fixes applied".
