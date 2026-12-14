# Motion

Every animation must pass the principles below. Then pick only what the project needs from the catalog.
Timings and easings come from `tokens.css`.

## Principles (checked in the scorecard)

| Rule | Implementation |
|---|---|
| Keep it fast | press ~100ms, state 180ms, enter 240ms, layout ≤ 300ms. Nothing over 300ms without a stated reason. |
| Never scale from 0 | Start at scale 0.9–0.97 + opacity 0. Icons may start at 0.6 when blurred. |
| Ease-out to enter **and** exit | `var(--ease-out)` = `cubic-bezier(0.2, 0, 0, 1)` both ways. Exits ~20% shorter than enters. |
| Ease-in-out for moving UI | Elements already on screen that move (reorder, layout, drawer slide) use `var(--ease-in-out)`. |
| Origin-aware popovers | Grow from the trigger: `transform-origin: var(--radix-popover-content-transform-origin)` (dropdown/tooltip/hover-card equivalents). Only modals scale from center. |
| Don't animate the next tooltip | The first tooltip uses `delayDuration={400}` and fades in. Set `skipDelayDuration` on the Provider, and when another tooltip opened within that window, show it with no transition (`data-[instant]:transition-none`). |
| Don't animate key presses | UI opened by a shortcut (⌘K, Esc, arrow focus) appears instantly. Press-scale applies only to pointer input (`:active` inside `@media (pointer: fine)` / check `e.detail > 0` or `pointerType`). |
| Don't animate frequent UI | Instant: tab switches, row selection, sidebar nav, command palette results, typing, sorting. |
| Hover the parent, move the child | `.group:hover .group-hover\:translate-x-0.5` on the arrow or icon. The card only changes fill. |
| Enlarge small tap areas | `relative` + `::before { content:""; position:absolute; inset:-8px; }` |
| No hover on touch | Every hover style goes inside `@media (hover: hover) and (pointer: fine)`. Tailwind v4: use the `hover:` variant (already hover-capable) and never rely on hover alone for information. |
| Blur between icons | Cross-fade + blur(4px) + scale 0.8 → 1, no rotation. |
| Chain with a stagger | 30–50ms per item, max ~6 items animated (the rest appear with the last), total < 300ms. |
| Move along arcs | Use curved paths for fly-to-target and speed-dial: Motion keyframes on x/y with different easings, or `offset-path`. |
| Scale + shadow mid-air | Drag start: scale 1.03 + `--shadow-float`. Drop: spring back to 1, shadow off. |
| Roll numbers, don't swap | Every changing number uses NumberFlow. |
| Fix shaky animation | Animate only `transform` and `opacity`. Add `will-change: transform` during the animation only, `backface-visibility: hidden` on jittery text, and round translate values to whole px. Never animate top/left/width/height. |
| 24fps decorative loops | Shimmer, skeleton, organic and gooey loops use `steps()` sized to 24fps (steps = seconds × 24). |
| Reduced motion | `useReducedMotion()` → fade only or none; the CSS fallback is in tokens. |

Baseline interactive element:
```css
.interactive { transition: background-color var(--dur-state) var(--ease-out), color var(--dur-state) var(--ease-out), transform var(--dur-press) var(--ease-out); }
@media (pointer: fine) { .interactive:active { transform: scale(0.98); } }
.interactive:focus-visible { outline: none; box-shadow: var(--focus-ring); } /* no transition on focus ring */
```

## Catalog

| # | Animation | Public | System | Use for |
|---|---|---|---|---|
| 1 | Number roll | ✓ | ✓ | KPI, counts, prices |
| 2 | Text-state swap | ✓ | ✓ | Save → Saving… → Saved |
| 3 | Gooey plus reveal | ✓ | FAB only | Speed dial, items on an arc |
| 4 | Icon swap (blur) | ✓ | ✓ | Copy→check, play→pause, theme |
| 5 | Success check | ✓ | ✓ | Peak-end of a flow |
| 6 | Checkbox check | ✓ | ✓ | Every checkbox |
| 7 | Hover: parent → child | ✓ | clickable cards | Arrow/icon nudge |
| 8 | Error shake | ✓ | ✓ | Invalid submit, wrong PIN |
| 9 | Input clear dissolve | ✓ | ✓ | Clear button |
| 10 | Skeleton reveal | ✓ | ✓ | Async content |
| 11 | Text reveal | ✓ | ✗ | Hero/section entry, once |
| 12 | Shimmer text | ✓ | AI/loading label | "Generating…" |
| 13 | Organic shimmer | ✓ | ✗ | Decorative highlight |
| 14 | Dropdown morph | ✓ | ✓ | Menus, selects (from trigger) |
| 15 | Toast open/close | ✓ | ✓ | Async results |

### 1. Number roll
```tsx
import NumberFlow from "@number-flow/react";
<NumberFlow value={total} format={{ style: "currency", currency: "PHP" }} className="tabular-nums"
  transformTiming={{ duration: 300, easing: "cubic-bezier(0.2,0,0,1)" }} spinTiming={{ duration: 300, easing: "cubic-bezier(0.2,0,0,1)" }} />
```

### 2. Text-state swap
```tsx
<button className="interactive min-w-28">
  <AnimatePresence mode="popLayout" initial={false}>
    <motion.span key={state} initial={{ opacity: 0, y: 6, filter: "blur(2px)" }}
      animate={{ opacity: 1, y: 0, filter: "blur(0px)" }} exit={{ opacity: 0, y: -6, filter: "blur(2px)" }}
      transition={{ duration: 0.18, ease: [0.2, 0, 0, 1] }}>{label[state]}</motion.span>
  </AnimatePresence>
</button>
```

### 3. Gooey plus reveal (arc, 24fps goo)
```tsx
<svg className="absolute size-0"><filter id="goo"><feGaussianBlur in="SourceGraphic" stdDeviation="6" result="b"/>
  <feColorMatrix in="b" values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 18 -7" result="g"/>
  <feComposite in="SourceGraphic" in2="g" operator="atop"/></filter></svg>
<div className="relative" style={{ filter: animating ? "url(#goo)" : "none" }}>
  <motion.button animate={{ rotate: open ? 45 : 0 }} transition={{ duration: 0.24, ease: [0.2,0,0,1] }}><Plus strokeWidth={1.5}/></motion.button>
  {actions.map((a, i) => {
    const angle = (-90 - i * 40) * Math.PI / 180, r = 72;           // items fan out on an arc
    return <motion.button key={a.id} initial={false}
      animate={open ? { x: Math.round(Math.cos(angle) * r), y: Math.round(Math.sin(angle) * r), opacity: 1, scale: 1 }
                    : { x: 0, y: 0, opacity: 0, scale: 0.9 }}
      transition={{ duration: 0.26, ease: [0.2,0,0,1], delay: open ? i * 0.04 : 0 }}
      onAnimationStart={() => setAnimating(true)} onAnimationComplete={() => setAnimating(false)} />;
  })}
</div>
```
The goo filter applies only while animating.

### 4. Icon swap (blur, no rotate)
```tsx
<AnimatePresence mode="popLayout" initial={false}>
  <motion.span key={copied ? "check" : "copy"} initial={{ opacity: 0, scale: 0.8, filter: "blur(4px)" }}
    animate={{ opacity: 1, scale: 1, filter: "blur(0px)" }} exit={{ opacity: 0, scale: 0.8, filter: "blur(4px)" }}
    transition={{ duration: 0.16, ease: [0.2,0,0,1] }}>
    {copied ? <Check size={16} strokeWidth={1.5}/> : <Copy size={16} strokeWidth={1.5}/>}
  </motion.span>
</AnimatePresence>
```

### 5. Success check
```tsx
<svg viewBox="0 0 24 24" className="size-12 text-[var(--success)]">
  <motion.circle cx="12" cy="12" r="10" fill="none" stroke="currentColor" strokeWidth="1.5"
    initial={{ pathLength: 0, opacity: 0 }} animate={{ pathLength: 1, opacity: 1 }} transition={{ duration: 0.3, ease: [0.2,0,0,1] }}/>
  <motion.path d="M7.5 12.5l3 3 6-6.5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"
    initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ delay: 0.2, duration: 0.22, ease: [0.2,0,0,1] }}/>
</svg>
```
Pair it with one confirmation line and the next action.

### 6. Checkbox check
```tsx
<motion.path d="M4 8.5l2.5 2.5L12 5.5" stroke="currentColor" strokeWidth="1.75" fill="none" strokeLinecap="round"
  initial={false} animate={{ pathLength: checked ? 1 : 0 }} transition={{ duration: 0.18, ease: [0.2,0,0,1] }}/>
```
The box fill fades to `--primary` over 120ms. Toggling from the keyboard (Space) is instant.

### 7. Hover: parent → child
```tsx
<a className="group flex items-center justify-between rounded-lg bg-[var(--surface-1)] p-4 transition-colors duration-[180ms] hover:bg-[var(--surface-2)]">
  <span>View invoices</span>
  <ArrowRight size={16} strokeWidth={1.5} className="transition-transform duration-[180ms] ease-[cubic-bezier(0.2,0,0,1)] group-hover:translate-x-0.5" />
</a>
```

### 8. Error shake
```tsx
const controls = useAnimationControls();
controls.start({ x: [0, -6, 6, -4, 4, 0], transition: { duration: 0.3, ease: "easeInOut" } });
```
Also set `aria-invalid`, apply the `--danger` hairline, and show helper text that explains the fix.

### 9. Input clear dissolve
```tsx
<AnimatePresence>{value && (
  <motion.span key="v" exit={{ opacity: 0, filter: "blur(4px)" }} transition={{ duration: 0.18, ease: [0.2,0,0,1] }}>{value}</motion.span>
)}</AnimatePresence>
```
Render the value as an overlay span during the exit, then reset the input and keep focus.

### 10. Skeleton reveal (24fps)
```css
.skeleton { background: var(--surface-2) linear-gradient(90deg, transparent, var(--skeleton-sheen), transparent) 0 0 / 200% 100%;
  border-radius: var(--radius-sm); animation: sk 1.25s steps(30) infinite; }
@keyframes sk { from { background-position: 200% 0 } to { background-position: -200% 0 } }
```
On reveal, the content fades in (opacity, 240ms) and the skeleton fades out. Skeletons must match the real layout.

### 11. Text reveal (Public, once per section)
```tsx
<motion.h1 initial="h" whileInView="s" viewport={{ once: true }} className="text-balance">
  {words.map((w, i) => <motion.span key={i} className="inline-block"
    variants={{ h: { opacity: 0, y: 8, filter: "blur(6px)" }, s: { opacity: 1, y: 0, filter: "blur(0px)" } }}
    transition={{ duration: 0.3, delay: Math.min(i * 0.03, 0.24), ease: [0.2,0,0,1] }}>{w}&nbsp;</motion.span>)}
</motion.h1>
```

### 12. Shimmer text (24fps)
```css
.shimmer-text { background: linear-gradient(90deg, var(--fg-tertiary) 40%, var(--fg) 50%, var(--fg-tertiary) 60%) 0 0 / 200% 100%;
  -webkit-background-clip: text; background-clip: text; color: transparent; animation: shimmer 1.5s steps(36) infinite; }
@keyframes shimmer { from { background-position: 100% 0 } to { background-position: -100% 0 } }
```

### 13. Organic shimmer (Public, 24fps)
```css
.organic { position: relative; overflow: hidden; isolation: isolate; }
.organic::after { content: ""; position: absolute; inset: -50%; z-index: -1; pointer-events: none;
  background: radial-gradient(40% 30% at 50% 50%, var(--organic-sheen), transparent 70%);
  animation: drift 6s steps(144) infinite alternate; }
@keyframes drift { 0% { transform: translate(-20%,-10%) rotate(0) } 50% { transform: translate(10%,15%) rotate(20deg) } 100% { transform: translate(20%,-5%) rotate(-10deg) } }
```

### 14. Dropdown menu morph (origin-aware)
```tsx
<DropdownMenu.Content asChild sideOffset={6}>
  <motion.div initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.97 }}
    transition={{ duration: 0.16, ease: [0.2,0,0,1] }}
    style={{ transformOrigin: "var(--radix-dropdown-menu-content-transform-origin)" }}
    className="rounded-md bg-[var(--elevated)] p-1 shadow-[var(--shadow-float)] ring-1 ring-[var(--hairline)]" />
</DropdownMenu.Content>
```
When the trigger is a pill or button, morph trigger → menu with a shared `layoutId` (ease-in-out, ≤ 300ms). Menus opened by keyboard appear instantly.

### 15. Toast open/close
```tsx
<Toaster position="bottom-right" toastOptions={{ duration: 4000, className: "bg-[var(--elevated)] ring-1 ring-[var(--hairline)] shadow-[var(--shadow-float)]" }} />
```
Use a semantic icon only (no colored background). Error toasts persist until dismissed; success toasts auto-dismiss.
