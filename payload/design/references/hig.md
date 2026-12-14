# Apple HIG, applied (owner 2026-12-14)

Apply builder/hig-taste; do not only cite it. Check each item below on the rendered page,
not in the code. A screen can use every token and still fail these checks.

- **Density.** Admin and work tables are compact; `tables.md` sets the row and header
  heights. Measure row height in the browser. 70px rows are a fail.
- **Sidebar.** Each row has a glyph from the project's one icon set. The current row is
  marked by a fill, `aria-current` and weight 500, never by colour alone.
- **Hierarchy.** Each page has one lead block the eye hits first, such as a large figure
  with its trend or the queue that needs action. A page where every block has equal
  weight is a fail.
- **Figures.** A figure has context: a delta with an arrow and a word ("up 18%"). Colour by
  meaning, not direction (more refunds is bad), and never by colour alone.
- **Accent means interactive.** Links, and row titles on hover, take the accent colour.
  Plain text never does. Row opening follows `tables.md`.
- **Detail pages.** Use inset grouped lists (a fill region with row hairlines, the one
  exception to the list border in `style.md`): label left, value right, an inset hairline
  between rows, groups 24px apart.
- **Surfaces.** Follow the surface rule in `style.md`. When the project mandates a border,
  never remove it wholesale. Never put a card inside a card.
- **Motion.** 150–250ms on hover, press, menus and toasts. Menus fade and scale from their
  trigger; menus opened by keyboard appear at once. Use none under reduced motion.
- **Chrome.** Optional: the large title collapses into the sticky bar on scroll. Blur goes
  on chrome only, with an opaque fallback.
- **Themes.** Support every theme the project supports, such as Light, Dark and System.
  Check contrast in each theme. A white chip with light text in dark mode is a fail.

## Mocks the owner can test

When the brief asks for a mock, build a clickable one: one page per screen, the real
navigation and working links, served and checked in a browser at the widths in `layout.md`,
in the light and dark themes. Static boards on a canvas are only for side-by-side
comparison, when the owner asks for them. Every link must resolve. Check this with a script,
and run it once against a known-broken link so that a clean result means something.
