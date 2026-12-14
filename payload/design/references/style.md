# Style rules (Step 3)


**Consistency across the whole portal or site (check this first)**
- Before building a new screen, read the project's existing tokens, components and layout shells, and reuse them. Make a new component only when no existing one fits, then use it everywhere that pattern appears.
- One component per pattern: one table, one form layout, one page header, one empty state, one dialog or side sheet, one toast style.
- Every page uses the same tokens, spacing, radius, icon stroke and motion timings. No one-off styles per page.
- The same action looks and sits the same everywhere: primary top-right on pages, bottom-right in dialogs, destructive last.
- Use the same term for the same thing on every screen (always "Customer", never "Client" on one page). Keep a short glossary in the project if one doesn't exist.
- Shared shells: one app shell for System (sidebar + header), one site shell for Public (nav + footer).
- `aos design audit "<path>"` flags any page that drifts from the shared components or tokens.

**Surfaces: flat, fill first, HIG behavior**
- A container is a fill step (`--surface-1/2/3`) OR a 1px `--hairline` border, never both. Tables, lists and form cards take the border; panels, figure tiles and charts take the fill. Inputs, table rows, dividers and popovers take hairlines.
- Shadows only on floating layers (menus, popovers, dialogs, toasts, dragged items), using `--shadow-float`.
- One separator per element: fill OR hairline OR shadow.
- Radius from the token scale only: 4/6/8/12/16.
- From HIG, take 44px targets, the 8pt grid, standard placements and deference (content first). Skip glass and vibrancy.

**Typography**
- Neo-grotesque sans; at most 2 families plus 1 mono.
- Weights 400/500/600 only. 600 is for page titles and the single key number.
- Build hierarchy with size, then opacity (`--fg` 100%, `--fg-secondary` 68%, `--fg-tertiary` 48%, `--fg-disabled` 32%), then tracking (display −0.02em, headings −0.01em, uppercase labels +0.04em) and leading (display 1.1, headings 1.25, body 1.5, tables 1.35).
- Reading width ≤ 68ch. `tabular-nums` on every numeric column.

**Text handling**
- *Fluid type:* headings use `clamp()` in rem (tokens provide `--text-fluid-*`). Rem units keep zoom working.
- *Truncate in the middle* for IDs, file names, emails, paths and hashes. Keep the start and end (`INV-2026…-0042`, `report_fin…_v3.pdf`), show the full value in a tooltip, and copy it whole. Prose titles truncate at the end.
- *Real punctuation:* curly quotes “ ” ‘ ’, apostrophe ’, ellipsis …, en dash for ranges (9–5), em dash —, × for dimensions, and a non-breaking space between number and unit. Straight quotes only in code.
- *Acronyms in caps:* PDF, API, SKU, PHP. Brands keep their own casing (iPhone, GitHub). Uppercase labels use `font-feature-settings: "case"`.
- *Auto hyphenation:* `hyphens: auto` plus the correct `lang`, on body text in narrow columns (cards, cells, mobile). Never on headings, buttons, labels or code. URLs and tokens get `overflow-wrap: anywhere`.
- *Line-clamped tiles:* titles clamp to 2 lines and descriptions to 2–3, with a reserved `min-height` (`min-h-[2lh]`) so grids stay even. The full text goes in a tooltip or detail view.
- *Wrapping:* `text-wrap: balance` on headings, `text-wrap: pretty` on paragraphs.

Snippets are in `references/typography.md`.

**Color (OKLCH)**
- Primary is the project's accent token (system blue by default); semantic colors (success, warning, danger, info) are tokens too. Never change them per page or per section.
- Color theory applies only to accent and category colors (tags, chart series, avatars). Hold L and C, rotate hue: analogous ±30°, split-complementary 180±30°, triadic 120°.
- Contrast: body ≥ 4.5:1, large text and UI ≥ 3:1, in both themes.
- No hard-coded hex or rgb. Tokens only.

**Dark mode (always ship both themes)**
- Elevation goes up through lighter fills, not shadows.
- No pure black backgrounds, no pure white body text.
- Use the dark variants of primary, semantic and category colors.
- Hairlines are white at 8–14% alpha. Dim photos slightly (`brightness(0.92)`).
- Set `color-scheme: light dark`. The toggle lives in the avatar menu or settings.

**Copy**
- Clear, clean, brief. The title states the screen's job.
- Labels are nouns. Buttons are verb + object ("Save invoice").
- Never say anything twice: label, placeholder and helper text don't repeat each other.
- Realistic domain data only; no lorem.
