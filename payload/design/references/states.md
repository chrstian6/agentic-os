# States — every view designs all of them

A screen is not done when the happy path looks right. Each async view and each control
designs these states before handoff, in light and dark.

## View states
- **Loading.** Under about 1 second show nothing new (no flash). Past that, a skeleton of
  the real layout: same blocks, same row heights, so nothing shifts when data lands.
  A spinner only inside a button or for an action with no layout. Never a full-page spinner.
- **Empty (first use).** Say what will appear here and give the one action that creates it.
  No illustration that takes more room than the action.
- **Empty (filtered).** Say nothing matches, name the active filters, offer "Clear filters".
- **Error.** Say what failed in plain words and what to do; keep the user's input; offer
  Retry. A failed block shows its error in place and the rest of the page still renders.
- **Partial.** Some data failed or is capped: show what loaded and say what is missing or
  "at least N". Never show a wrong total.
- **No permission.** Hide what the user can never do. Show a disabled control with the
  reason only when the user could gain access.
- **Success.** Confirm in a toast or inline, then land on the result (the created item).

## Control states
Rest, hover (pointer only), focus-visible, pressed, disabled (with the reason nearby),
invalid (message under the field, `aria-invalid`), loading (the control keeps its width).

## Live data
Announce changes politely (`aria-live="polite"`), never move the row under the pointer,
and mark stale data with its age.
