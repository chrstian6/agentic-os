# Typography snippets

## Fluid type (tokens provide these)
```css
h1.display { font-size: var(--text-fluid-display); letter-spacing: var(--tracking-display); line-height: 1.1; text-wrap: balance; }
h1 { font-size: var(--text-fluid-h1); letter-spacing: var(--tracking-heading); line-height: 1.2; text-wrap: balance; }
h2 { font-size: var(--text-fluid-h2); line-height: 1.25; text-wrap: balance; }
p  { text-wrap: pretty; max-width: 68ch; }
```

## Middle truncation
```tsx
export function MiddleTruncate({ value, head = 10, tail = 6 }: { value: string; head?: number; tail?: number }) {
  // Keep a file extension whole in the tail
  const ext = value.match(/\.[a-z0-9]{1,5}$/i)?.[0] ?? "";
  const t = Math.max(tail, ext.length + 3);
  const short = value.length <= head + t + 1 ? value : `${value.slice(0, head)}…${value.slice(-t)}`;
  return (
    <Tooltip content={value}>
      <span className="font-mono tabular-nums" title={value} aria-label={value}
        onCopy={(e) => { e.preventDefault(); e.clipboardData.setData("text/plain", value); }}>
        {short}
      </span>
    </Tooltip>
  );
}
```
For layouts where the width varies, use a flex pair: the head gets `truncate min-w-0` and the tail gets `shrink-0`.

## Punctuation helper (UI strings, not code)
```ts
export const typeset = (s: string) => s
  .replace(/(^|[\s(\[{"'])"/g, "$1“").replace(/"/g, "”")
  .replace(/(^|[\s(\[{])'/g, "$1‘").replace(/'/g, "’")
  .replace(/\.\.\./g, "…")
  .replace(/(\d)\s?-\s?(\d)/g, "$1–$2")
  .replace(/(\d)\s?x\s?(\d)/g, "$1×$2")
  .replace(/(\d) (kg|g|ml|L|cm|mm|m|km|px|%|PHP|USD)\b/g, "$1 $2");
```
It's better to author strings with correct characters in the first place. Use the helper for user or CMS content.

## Acronyms
- Write PDF, API, SKU, PHP, CSV, ID, OTP. Never title-case them.
- Uppercase labels:
```css
.label { text-transform: uppercase; font-size: var(--text-xs); letter-spacing: var(--tracking-label); font-feature-settings: "case"; color: var(--fg-tertiary); font-weight: 500; }
```

## Hyphenation
```html
<html lang="en">  <!-- or fil / en-PH per content -->
```
```css
.prose-narrow, .card p, td { hyphens: auto; -webkit-hyphens: auto; hyphenate-limit-chars: 7 3 3; }
h1, h2, h3, button, label, code, .label { hyphens: manual; }
.break-anywhere { overflow-wrap: anywhere; } /* URLs, tokens, emails */
```

## Line-clamped tiles (even grids)
```tsx
<article className="grid grid-rows-[auto_1fr_auto] gap-2 rounded-lg bg-[var(--surface-1)] p-4">
  <h3 className="line-clamp-2 min-h-[2lh] text-[var(--text-base)] font-medium leading-[1.3] [hyphens:auto]" title={title}>{title}</h3>
  <p className="line-clamp-3 min-h-[3lh] text-sm text-[var(--fg-secondary)] [hyphens:auto]">{desc}</p>
  <footer className="text-xs text-[var(--fg-tertiary)]">{meta}</footer>
</article>
```
The grid parent uses `grid-cols-[repeat(auto-fill,minmax(240px,1fr))]` so rows align.
