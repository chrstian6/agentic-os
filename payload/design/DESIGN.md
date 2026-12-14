# aos design

## What it is

`aos design` is the owner's UI standard, run as a command like `aos plan`. It produces interfaces people use without retraining. Every element earns its place: remove it and the task gets harder, or it goes. It is a five-step workflow that ends in a scored gate. Details live in `design/references/`. Read the ones each step names, or print one with `aos design --show <part>`.

Order of authority: WCAG AA, then the project's own design rules or tokens, then this standard. Inside the standard, the more specific part wins: `tables`, `layout`, `states` over `hig`, `hig` over `style`, `style` over `laws`. The other parts do not restate this order. Where `builder/hig-taste` differs, this standard wins whenever `aos design` was run. Owner taste and the decisions log live in the vault note `Design Preferences`; read it when the vault is linked.

## When it applies

Any task that builds, restyles or reviews UI: public sites, dashboards, admin and management tools, components, forms, empty states. Commands: `aos design "<task>"` (build brief), `aos design audit "<path>"` (score only, change nothing), `aos design tokens` (theme setup only), `aos design --show <part>`. From Claude Code: `/agentic-os:aos design "<task>"`.

## When it does not

Backend, data, CLI or infra work with nothing a user sees. Motion-video work (use remotion-product-demo). When a project ships its own design system, follow it and use this standard only for what it leaves open.

## How to use it

1. **Classify.** Write `Mode: Public` (marketing, landing, blog, portfolio) or `Mode: System` (dashboard, admin, billing, POS, booking backend, CMS). Classify each surface separately. Then name the closest 1–2 references from `design/references/examples.md` (Vercel, Apple, Foundable, Jiggicons, Notion). shadcn/ui is always the component baseline.
2. **Stack.** Next.js + TypeScript, Tailwind v4, shadcn/ui on Radix (variables mapped to `design/references/tokens.css`), the project's one icon set (Lucide outline at stroke 1.5 by default), Motion, Sonner, cmdk, Vaul, TanStack Table, NumberFlow, next-themes. Inter or Geist, Geist Mono for numbers and IDs. An existing project keeps its stack and adopts the tokens.
3. **Build with the rules.** Apply `design/references/style.md` (consistency first; flat fill-first surfaces with hairlines only where needed; weights 400/500/600; hierarchy by size, opacity, tracking and leading; fixed primary and semantic OKLCH colors, with color theory only for category colors; dark mode always), `design/references/typography.md` (fluid type, middle truncation, curly punctuation, caps acronyms, hyphenation, clamped tiles), `design/references/laws.md` (10 UX laws as checks) and `design/references/never.md`.
4. **Animate.** Apply the principles in `design/references/motion.md`, then pick only the needed animations from its catalog of 15. Animate infrequent, pointer-driven state changes. Keep frequent or keyboard-driven UI instant. Ease-out in and out, ease-in-out for things moving on screen, never scale from 0, under 300ms, decorative loops at 24fps, honor reduced motion.
5. **Score.** Run `design/references/scorecard.md` and end with the scorecard line.

## Common mistakes

- Styling one page differently from the rest of the portal.
- Bold weights and color doing the hierarchy instead of size and opacity.
- Changing the primary or semantic palette per page or section.
- Animating everything, including tabs, row selection and ⌘K results.
- Borders, fill and shadow stacked on the same card.
- Redundant copy: label, placeholder and helper text saying the same thing.
- Shipping light mode only.

## Verification

Pass = hierarchy ≥ 8/10, with 0 never-list hits, 0 failed law checks, 0 motion violations, consistency passing and Layout/Tables/States passing. Run `python3 skills/builder/anti-ai-slop/check.py <file>` on changed markup when available. When the owner approves or rejects a design, add one line to the `Design Preferences` decisions log: date, surface, decision, reason.

## Example

```
Mode: System · refs: Vercel + Notion · shadcn blocks (sidebar-07)
Hierarchy: 8.5/10 (focal 2, size 2, weight 2, spacing 1.5, color 1) | Never-list: 0 | Laws failed: none | Motion: pass | Consistency: pass | Layout/Tables/States: pass
Fixes applied: moved Export into ⋯ menu (Hick); tab switch made instant (frequent UI); invoice IDs middle-truncated
```
