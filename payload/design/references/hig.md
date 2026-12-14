# Apple HIG, applied (owner 2026-12-14)

builder/hig-taste is a standard to apply, not to cite. Where the project's design rules set a
value (a row height, a radius, a theme list), the project's value wins over the numbers here. Each item below is checked by
measuring the rendered page, not by reading the code. A screen that only "follows the
tokens" can still read as lifeless and fail.

- **Density.** Admin and work tables are compact: 40px rows (44px on touch) under a 36px
  head, one line per cell. Measure row height in the browser. A second line in a cell
  belongs in its own column, Table settings or the detail page. 70px rows are a fail.
- **Sidebar.** Each row has a glyph from the project's one icon set. The current row is
  marked with an accent tint and `aria-current`, never grey alone.
- **Hierarchy.** Each page has one lead block the eye hits first, such as a large figure
  with its trend or the queue that needs action. A page where every block has equal
  weight is a fail.
- **Figures.** A figure has context: a delta with an arrow and a word ("up 18%"), in
  green or red, never colour alone.
- **Accent means interactive.** Links, and row titles on hover, take the accent colour.
  Plain text never does. A whole row may open its detail page, with its own controls
  excluded.
- **Detail pages.** Use inset grouped lists: label left, value right, an inset hairline
  between rows, groups 24px apart.
- **Surfaces.** Never remove a project-mandated border wholesale. Tables, lists and form
  cards keep their 1px border. Figures and charts may sit on a solid fill panel instead.
  Never put a card inside a card.
- **Motion.** 150–250ms on hover, press, menus and toasts. Menus fade and scale in. Use
  none under reduced motion.
- **Chrome.** The large title collapses into the sticky bar on scroll. Blur goes on chrome
  only, with an opaque fallback.
- **Themes.** Support every theme the project supports, such as Light, Dark and System.
  Check contrast in each theme. A white chip with light text in dark mode is a fail.

## Mocks the owner can test

When the brief asks for a mock, build a clickable one: one page per screen, the real
navigation and working links, served and checked in a browser. Check at least 375 and
1280 wide, and the light and dark themes. Static boards on a canvas are only for side-by-side
comparison, when the owner asks for them. Every link must resolve. Check this with a script,
and run it once against a known-broken link so that a clean result means something.
