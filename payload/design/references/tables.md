# Tables — data tables in System mode

Sources: Carbon data table (row heights 24/32/40/48, header matches body), Material 3
density (4dp steps), GitHub Primer data table. One table component for the whole product.

## Density
- Row heights on Carbon's scale: 24, 32, 40, 48px. Admin and work tables default to
  40px. 48px only when the lead cell wraps to two lines. 24px only for read-only tables
  (no row controls). The header row is the same height as the body rows. Touch
  (`pointer: coarse`) raises interactive rows to 44px.
- Offer density (compact, default, comfortable) as a user setting when people live in the
  table all day. Remember the choice.
- One cell gutter (12–16px) on every head and body cell, so columns align.

## Cells
- One line per cell; only the lead cell may wrap to two. A second fact goes in its own
  column, a hidden column, or the detail page. Long text truncates with an ellipsis and a tooltip; IDs truncate in the middle.
- Text and status left-aligned. Numbers, money and dates right-aligned with
  `tabular-nums`, and their heads right-aligned too.
- The first (lead) column names the row. Its text is the link to the detail page. A click
  anywhere else on the row may also open it; checkboxes, buttons and menus are excluded.
  Weight 500, others 400.
- Status is a word, with a dot if the project uses one. Never colour alone.
- Empty cell: an em dash, muted. Never "null", "N/A" or blank.

## Header and toolbar
- Sticky header. Sentence-case labels, 12–13px, muted. Sortable heads show the sort
  direction with `aria-sort`; one sort at a time unless the user asks for more.
- Toolbar above the table, outside its card: search (Enter searches), filters, then
  column and density settings. A filter shows its active value and a clear control.
- The count of results sits in the toolbar or the pager ("Showing 1–25 of 312").

## Row actions
- At most one visible action per row (usually View or the next step), then a "…" menu.
  The menu lists the next step first, destructive items last after a separator, where
  irreversible ones confirm and reversible ones act at once with Undo (`states.md`). A disabled item says why.
- Row selection: a checkbox column, select-all in the head (current page), and the bulk bar
  from `layout.md`.

## Accessibility
- A visible title or `aria-label` names the table; heads use `scope="col"`; the lead cell
  is a row header (`scope="row"`).
- Sort buttons live inside the head cell; `aria-sort` sits on the head cell.
- Row actions have a name that includes the row ("Actions for Order 1042").

## Paging and scale
- Pagination for work tables (users return to a place); "load more" or infinite scroll for
  feeds. Page sizes 25, 50, 100. Keep filters and page in the URL.
- Virtualise past about 500 rendered rows.

## Small screens
- No sideways scroll on desktop when a column can be hidden; hide by priority from the real
  widths.
- Under 640px rows stack: label over value, the lead first, the "…" pinned top-right.

## States
Loading shows skeleton rows of the real height; empty and filtered-empty differ ("No lots
yet" with the create action, versus "No lots match these filters" with "Clear filters").
See `states.md`.
