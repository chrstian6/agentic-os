# The Never List

Any hit is a defect. Fix it before handoff.

## Consistency
- One-off styles, colors or spacing on a single page
- A second version of an existing pattern (another table style, another page header, another empty state)
- The same action placed or styled differently on different pages
- Different words for the same thing across screens

## Visual
- Purple→blue or rainbow gradients, gradient text, mesh blobs, aurora backgrounds
- Glassmorphism / frosted cards as the default surface
- Glow shadows, neon outlines, colored shadows; heavy shadows on static cards
- Cards nested in cards; fill + border + shadow on one element
- Pills or `rounded-3xl` on everything; radius off the token scale
- Changing primary or semantic colors per page or section; random accent colors per section; hard-coded hex or rgb
- Low-contrast gray-on-gray text (< 4.5:1 for body)
- Dark mode made by inverting colors; pure black backgrounds; pure white body text
- Decorative 3D blobs, abstract stock illustrations, fake dashboard screenshots

## AI tells (2026)
- Generator defaults left untouched when the project has its own tokens: indigo-500 accent, default radius, default shadows. Use the project's tokens.
- Three equal cards in a row as the answer to every section
- A thick coloured left border on a rounded card or callout
- Dashboard tiles of equal weight: nothing leads, so nothing reads
- Sizes picked one by one from Tailwind's default scale (12/14/16/18/24/30/36/48/60/72) instead of the project's ramp. shadcn's `text-sm` and `text-xs` inside components are fine.
- Sparkles, rockets or emoji as section icons
- Fake metrics: invented counts, ratings, "trusted by 10,000 teams", watcher numbers with no data behind them
- Generic copy that fits any product ("Manage everything in one place")
- Admin exception: in System UI, plain and consistent beats distinctive. Do not add flair to escape a tell; remove the tell.

## Typography
- Weights 700+; bold body text; all-caps paragraphs
- More than 2 font families (+1 mono)
- Centered body text over 2 lines; lines over 80ch
- Fixed px headings that don't scale (use fluid tokens)
- Straight quotes, three-dot ellipses or hyphens for ranges in UI copy
- Title-cased acronyms (Pdf, Api, Sku)
- End-truncated IDs, file names, emails or paths (truncate in the middle)
- Card grids with uneven heights from unclamped text
- Hyphenation on headings, buttons, labels or code

## Icons
- Emoji as icons; more than the project's one icon set (by default Lucide, with Jiggicons outline the only allowed pair); filled and outline mixed; a stroke that differs from the set's
- Decorative icons on every heading
- Icon-only buttons without a tooltip or `aria-label`

## Layout
- The generic hero (centered headline + two buttons + three feature cards) as the default Public layout
- Bento grids of placeholder content
- "Welcome back, User!" banners on every dashboard
- KPI cards without a comparison (delta or period)
- More than one primary button per view
- Full-page spinners
- Modals for tasks that need context (use a side sheet)
- Horizontal scroll on desktop tables when columns could be hidden

## Components
- Mixing component kits (MUI, Chakra, DaisyUI, etc.) with shadcn/ui; editing a shadcn component per page instead of once in `components/ui`
- Copying a reference's logo, mascot, brand colors or illustrations (borrow principles only)
- Animated icons or icon sounds on frequent UI

## Copy
- "Unlock", "Supercharge", "Seamless", "Elevate", "Revolutionize", "Empower", "Effortless", "Next-level", "Leverage", "Harness"
- "Welcome to the future of…", "In today's fast-paced world…"
- Lorem ipsum or "Item 1 / Item 2" placeholder data
- Label, placeholder and helper text repeating each other
- "Submit", "Click here", "OK" as button text
- Exclamation marks in System UI
- Restating the page title in the first paragraph

## Motion
- Scaling from 0
- Ease-in on exits
- Animating `top`, `left`, `width` or `height`
- Staggered fade-in of every card on page load; staggers over 300ms total
- Bouncy springs (bounce > 0.15); parallax in System UI
- Animating keyboard-triggered UI or high-frequency UI (tabs, row select, nav, ⌘K results)
- Delayed or animated repeat tooltips
- Popovers scaling from center instead of their trigger
- Hover effects on touch devices; hover-only information
- Swapping digits instead of rolling them
- Rotating icon swaps (use blur)
- UI durations over 300ms without a stated reason
- Decorative loops at full refresh rate (cap at 24fps)
- Ignoring `prefers-reduced-motion`
