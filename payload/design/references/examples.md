# Reference examples — what to borrow from each

Use these as the quality bar, not as templates. Borrow the *principle*. Never copy logos, brand colors, illustrations, mascots or exact layouts. Our tokens stay ours.

## How to use them
1. After classifying the mode, pick the closest 1–2 references from the table.
2. shadcn/ui is always the component baseline. Name the other references in the plan ("System, closest refs: Vercel dashboard + Notion sidebar").
3. While building, ask: "Would this screen look out of place next to the reference?" If yes, simplify.

| Reference | Closest mode | Borrow |
|---|---|---|
| Vercel | System + Public (dev tools) | Restraint, Geist type, hairlines, density, monochrome UI |
| Apple | Public + HIG behavior | Typography hierarchy, deference, whitespace, motion physics |
| Foundable | Public (product/SaaS landing) | Friendly clarity, guided steps, product-in-context visuals |
| Jiggicons | Icons + micro-motion | Meaningful per-icon motion, spring physics, reduce-motion respect |
| Notion | System (content/workspace tools) | Calm neutral canvas, consistent blocks, keyboard-first |
| shadcn/ui | System + component baseline | Neutral defaults, composable primitives, consistent states, blocks |
| Material 3 (Google) | System + Public | Density scale in 4dp steps, state layers, motion tokens |
| Carbon (IBM) | System, data-heavy | Data table sizes and anatomy, toolbar and batch actions |
| Fluent 2 (Microsoft) | System, enterprise | Calm neutral surfaces, command bar, clear focus states |
| Atlassian | System, management tools | List-detail flows, inline edit, empty states that teach |
| Primer (GitHub) | System, developer tools | Data table guidelines, dense lists, quiet chrome |

## Vercel (dashboard + site)
- **Monochrome UI, one accent.** Color only shows up for status and the primary action.
- **Hairlines over boxes.** 1px low-contrast separators, flat fills, almost no shadow.
- **Geist Sans + Geist Mono.** Mono for IDs, hashes, durations and URLs, with tabular numbers.
- **Density without clutter.** Deployment lists show many rows, each scannable at a glance: status dot · name · branch · time.
- **Status as small semantic dots and badges**, never full colored rows.
- **⌘K everywhere**; keyboard shortcuts shown in menus.
- **Avoid copying:** black-and-white branding and the triangle mark.

## Apple (apple.com + HIG)
- **Hierarchy by size and weight contrast, not color.** One headline per section, a short supporting line, generous whitespace.
- **Deference:** UI chrome recedes and the content (product, data) is the hero.
- **Precise typography:** tight display tracking, comfortable body leading, balanced line breaks.
- **Motion feels physical:** springs, continuity between states, nothing gratuitous.
- **HIG behaviors:** 44pt targets, standard placements, clear primary action, consistent controls.
- **Avoid copying:** SF Pro outside Apple surfaces, product imagery, glass/vibrancy materials (our style is flat).

## Foundable (foundable.com)
- **One clear promise in the hero,** then the product shown working (real screens, not abstract art).
- **Numbered steps** that explain the flow in three or four beats (Goal-Gradient + Miller).
- **Feature sections** with a small heading, one short line and a product snippet. No walls of text.
- **Social proof row,** a short stats block, then an FAQ. That's a predictable Public-site rhythm (Jakob).
- **Sparse density,** short lines and big section breaks.
- **Friendly brand moments** live in illustration and imagery, not in the UI chrome.
- **Avoid copying:** its mascot, sky imagery and blue. Repeat CTAs only as one consistent primary button style.

## Jiggicons (jiggicons.com)
- **Every motion means something:** the icon moves like the thing it depicts (a bell swings, a rocket lifts). This is the bar for our icon swaps and success moments.
- **Spring physics,** not stock wiggles. Each icon has a short, specific motion.
- **Named layers** let parts of an icon move independently.
- **Respects Reduce Motion.** Sound is optional and mutable.
- **Usage in our stack (optional, licensed):**
  - Use the Jiggicons **outline** variant only, to match Lucide's outline style.
  - Reserve animated icons for peak-end and empty-state moments (success, onboarding, empty lists), never for frequent UI.
  - Sound is **off by default** in System UI.
  - Lucide stays the base set. Check that stroke weight matches before mixing the two on one screen.
- **Avoid copying:** glass, duotone or solid styles in our UI; sound on every interaction.

## Notion (app)
- **Calm neutral canvas:** warm off-white or dark gray, with very little color used for meaning.
- **Consistent building blocks:** the same block, page header and database view patterns everywhere (our consistency rule).
- **Sidebar IA:** workspace → sections → pages, collapsible, with drag-to-reorder (ease-in-out, scale + shadow mid-air).
- **Keyboard-first:** `/` commands, ⌘K search, shortcuts that act instantly (no animation on key presses).
- **Progressive disclosure:** controls appear on hover or focus (pointer only), keeping the canvas clean (Hick).
- **Inline editing** over forms where possible (Tesler).
- **Avoid copying:** its serif and illustration style, emoji page icons as UI icons.

## shadcn/ui (ui.shadcn.com: docs, examples, blocks)
- **The component baseline.** Every component we use starts from shadcn/ui on Radix: same API, same states, same spacing. This is how the consistency rule gets enforced.
- **Neutral by default:** a gray palette, one primary, small radius, hairline rings on inputs and popovers, minimal shadow.
- **Every state is designed:** hover, focus-visible ring, disabled, invalid (`aria-invalid`), loading, for every component.
- **Composition over configuration:** small primitives (`Card`, `CardHeader`, `CardContent`) composed per screen, never a new one-off component.
- **Blocks as layout starting points:** sidebar shells, dashboards, auth and settings pages. Use a block for the app shell, then apply our tokens.
- **Theming through CSS variables,** so our `tokens.css` maps onto shadcn variables (`--background` → `--bg`, `--primary` → `--primary`, `--muted` → `--surface-1`, `--border` and `--input` → `--hairline`, `--ring` → focus ring color). Keep shadcn's variable names in `components/ui` and point them at our tokens.
- **Charts** use shadcn's chart wrapper (Recharts) with `--cat-*` tokens.
- **Install:** `npx shadcn@latest init`, then `add` per component. Components are owned code, so adjust them once in `components/ui`, never per page.
- **Avoid copying:** the default "new-york" look as-is without our tokens; mixing in other kits (MUI, Chakra, DaisyUI) next to it.

## Per-project mapping (defaults)
| Project type | Refs |
|---|---|
| Admin, dashboards, billing, records | Vercel + Notion, built on shadcn blocks |
| Booking / POS / management backends | Vercel + Apple HIG behavior |
| Marketing and company sites | Apple + Foundable |
| Product landing for a SaaS | Foundable + Vercel |
| Success, onboarding and empty states | Jiggicons motion principles |

## Material 3 (Google)
- **Density as a scale:** each step changes component height by 4dp; tables and lists may go dense, touch targets stay 48dp.
- **State layers:** hover, focus and pressed are one overlay at set opacities on any surface, so every state matches.
- **Avoid copying:** dynamic colour from wallpaper, large rounded FABs and Roboto in our UI.

## Carbon (IBM)
- **Data tables done fully:** row heights 24/32/40/48, header the same height as rows, toolbar and pagination at row height, batch-action bar on selection.
- **Grid discipline:** a 2x grid and strict column alignment make dense data readable.
- **Avoid copying:** IBM Plex, square corners everywhere and Carbon blue.

## Fluent 2 (Microsoft)
- **Enterprise calm:** neutral layers, one accent, strong focus rings, a command bar above content.
- **Avoid copying:** Acrylic and Mica materials and Segoe.

## Atlassian
- **Management flows:** list to detail to inline edit; empty states say what the space is for and offer the first action.
- **Avoid copying:** its blue, illustrations and lozenge colours.

## Primer (GitHub)
- **Dense, quiet lists:** the title leads, metadata is muted and small, one action per row, status as an icon plus a word.
- **Data table guidance:** sortable heads, row actions in a menu, responsive stacking.
- **Avoid copying:** the octicon set mixed with ours and GitHub green.

