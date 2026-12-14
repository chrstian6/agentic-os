# Layout — dashboards, management pages, page anatomy (System mode)

Sources: Carbon and Material 3 for density and data; NN/g eye-tracking for scanning.
Values without a source are this standard's convention.

## Page anatomy (every System page, in this order)
1. Page header: breadcrumb or back link, title left, one primary action right, other
   actions in a "…" menu.
2. Section tabs, when the page has views of one thing.
3. Toolbar: search first, then filters, then view options (columns, density, export).
4. Content: the table, list, form or board.
5. Pager or "load more" at the foot of the content, never above it.

The same order on every page is the consistency check. Filters sit in the same place on
every list in the product.

## Visible actions (the count)
- Page header: one primary, the rest in "…".
- Toolbar: up to 3 controls besides search.
- Table row: one visible action, the rest in "…" (`tables.md`).

## Dashboard
- **One lead block.** Top left, where the eye starts (F-pattern on dense pages). It is the
  one number or queue that needs the user: a large figure with its trend, or the work
  waiting. Every other block is visibly smaller. Equal tiles fail.
- **Summary, then diagnosis, then action.** Row 1: 3–4 figures with a delta and a period
  ("up 18% vs last week"). Row 2: one chart that explains them. Row 3: the lists to act on
  (needs you, ending soon), each with at most 5 rows and a "View all" link.
- **Charts:** bar for comparison, line for change over time, scatter for relation. No pie
  with more than 3 slices, no 3D, no dual axes. Bars start at zero. At most 4 series; the
  legend sits above the plot or labels sit on the lines. Label axes and units; show the
  value on hover and in a table for screen readers. An empty or partial chart says so in
  the plot area (`states.md`).
- **No vanity:** no welcome banner, no chart without a decision behind it, no figure
  without a comparison. A metric with no real data is left out, never faked.
- **Grid:** 12 columns, 24px gutters on desktop; blocks snap to 3, 4, 6 or 12 columns.
  One column under 640px, in priority order.

## Management pages (list → detail → edit)
- **List:** page header, toolbar, table. Filters live in the toolbar. Past 5 filters, use a
  left filter column, and then use it on every list in the product. Status filters are tabs with counts or one
  status select, not both.
- **Row opening** follows `tables.md`: the lead cell is the link.
- **Quick edit in a side sheet** (480px, from the right) when the task needs the list as
  context. Full edit on its own page when it has more than one section.
- **Detail page:** back link, title with its status in words, a meta line, one next-step
  action, the rest in a "…" menu. Then figures, then inset grouped lists (label left, value
  right, a hairline between rows, groups 24px apart). A side column (320–360px) from
  1280px holds history and related items.
- **Bulk actions:** a bar appears when rows are selected, above the table, sticky under the
  header: "N selected", the actions, "Clear selection". Never shift rows when it appears.
  Destructive bulk actions: irreversible ones confirm; reversible ones act at once and offer Undo (`states.md`); a confirm names the count ("Delete 12 lots").
- **Create:** a page or a side sheet, never a modal with more than 4 fields. Single column,
  labels above fields, required by default, optional fields marked "Optional".

## Forms
- One column, labels above fields, field width matched to the expected value.
- Validate a field when it loses focus, then all fields on submit. On submit failure, show
  an error summary at the top that links to each field, and move focus to the first one.
- Save sits at the end of the form (or in a sticky bar on long forms). Leaving with unsaved
  changes asks first.

## Navigation and search
- Sidebar groups of at most 7 rows, at most 2 levels deep. Breadcrumbs from level 3.
- Tabs, filters, sort and page live in the URL, so Back and shared links restore the view.
- ⌘K (Ctrl K) opens one search: recent items first, results grouped by type, keyboard-first with every result also clickable,
  and an empty result that offers the full search page.

## Widths
Plan at 375, 768, 1024, 1280 and 1440. Check in a browser at least at 375 and 1280, in
light and dark. Content is fluid beside the sidebar up to a cap
(about 1600px), then centred. Count the columns that fit at each width from the real cell
padding before choosing which to hide.
