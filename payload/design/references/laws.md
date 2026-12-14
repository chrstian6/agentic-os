# UX laws as testable rules

Each law has checks. A failed check is a defect, not a matter of taste.

## Jakob's Law — users expect your UI to work like others they know
- Logo top-left links home. Global search top or ⌘K. Account, settings and logout live in the avatar menu, top-right.
- System UI: left sidebar nav, page title + primary action top-right of the content, filters above tables.
- Standard controls only: native-feeling selects, checkboxes and switches. No custom gesture the user must discover.
- Destructive actions sit last, in red, and ask for confirmation.

## Hick's Law — more choices, slower decisions
- One primary button per view (or per dialog).
- At most 3 visible actions per row or toolbar; the rest go in a "More" (⋯) menu.
- Progressive disclosure: advanced settings collapsed by default.
- Selects with more than 7 options become searchable comboboxes.

## Fitts's Law — big and near is fast
- Hit targets ≥ 44×44px (≥ 32px in dense desktop tables, with padding to make up the hit area).
- The primary action sits where the task ends (bottom-right of forms and dialogs, top-right of pages).
- Dangerous and safe actions are never adjacent without spacing (≥ 16px).
- Row actions are clickable across the whole row, not only on the text.

## Von Restorff Effect — the different thing gets remembered
- Exactly one emphasized element per region: the primary button, the key KPI, or the alert.
- Emphasis uses one channel at a time: color OR size OR weight, not all three.
- Badges and colored text are reserved for status that matters.

## Doherty Threshold — respond in under 400ms
- Visual feedback within 100ms of any input (press state).
- Optimistic UI for create, update and toggle actions; roll back with a toast on failure.
- Skeletons instead of spinners for content; spinners only inside buttons.
- Prefetch on hover/intent for navigation.

## Miller's Law — chunk information
- At most 7 nav items per group; group with section labels.
- Forms longer than 7 fields get sections or steps.
- Long numbers are chunked: phone `0917 123 4567`, account `1234-5678`, currency with separators.
- Tables show 5–7 key columns by default; the rest are toggleable.

## Tesler's Law — complexity has to live somewhere; put it in the system
- Smart defaults (today's date, last-used values, the current user).
- Auto-fill from known data; derive instead of asking (compute totals, infer type).
- Inline validation that explains the fix, not just the error.
- Bulk actions for repetitive work.

## Goal-Gradient / Goal-oriented design
- Each screen has one job, stated in its title.
- Multi-step flows show progress (Step 2 of 4).
- Empty states say what to do next, with one action.

## Aesthetic-Usability Effect
- Polish counts as usability. Use consistent radius, spacing, alignment and icon stroke.
- Everything aligns to the 8pt grid (4pt for fine adjustments).

## Peak-End Rule — people judge by the peak and the end
- Design the success moment: success check + short confirmation + the next sensible action.
- Make errors humane: say what happened and how to fix it, and keep the user's input.
- The end of a flow lands somewhere useful (the created item, not a blank list).
