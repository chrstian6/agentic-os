"""`aos design` - the owner's anti-slop UI standard as a command, like `aos plan`.

    aos design "<task>"              brief: mode, references, stack, steps, gate
    aos design audit "<path>"        brief for scoring an existing screen (change nothing)
    aos design tokens                brief for theme setup only
    aos design --show <name>         print a part of the standard as text

The standard itself is data in <root>/design/: DESIGN.md plus references/*.
"""
import os
import re

from . import paths

PARTS = {
    "standard": ("DESIGN.md", "the workflow and order of authority"),
    "style": ("references/style.md", "consistency, surfaces, type, color, dark mode, copy"),
    "typography": ("references/typography.md", "fluid type, middle truncation, punctuation, acronyms, hyphens, clamped tiles"),
    "laws": ("references/laws.md", "the 10 UX laws as pass/fail checks"),
    "motion": ("references/motion.md", "motion principles and the 15-animation catalog"),
    "never": ("references/never.md", "the never list"),
    "tokens": ("references/tokens.css", "OKLCH light/dark tokens, type scale, radius, timings"),
    "examples": ("references/examples.md", "Vercel, Apple, Foundable, Jiggicons, Notion, shadcn"),
    "layout": ("references/layout.md", "page anatomy, dashboards, list-detail-edit management pages"),
    "tables": ("references/tables.md", "data tables: density, alignment, toolbar, row actions, paging"),
    "states": ("references/states.md", "loading, empty, error, partial, no-permission and control states"),
    "hig": ("references/hig.md", "Apple HIG measured in the browser: density, rail, lead block, themes; clickable mocks"),
    "scorecard": ("references/scorecard.md", "the gate: hierarchy, never list, laws, motion, consistency"),
}

PUBLIC = ("landing", "marketing", "website", "homepage", "home page", "blog", "portfolio",
          "pricing page", "about page", "hero", "public site", "docs home", "company site")
SYSTEM = ("dashboard", "admin", "portal", "management", "billing", "pos", "booking", "cms",
          "backend ui", "settings", "table", "report", "inventory", "records", "registrar",
          "tracker", "crm", "console", "panel")
REFS = {
    "System": ["Vercel", "Notion"],
    "Public": ["Apple", "Foundable"],
}
STACK = ["Next.js + TypeScript (Astro for static Public sites)", "Tailwind CSS v4 + design/references/tokens.css",
         "shadcn/ui on Radix (variables mapped to tokens)", "Lucide outline, stroke 1.5 (Jiggicons outline optional for peak moments)",
         "Motion + CSS", "Sonner, cmdk, Vaul, TanStack Table, NumberFlow, next-themes",
         "Inter or Geist; Geist Mono for numbers and IDs"]
GATE = "hierarchy >= 8/10, never-list 0, laws failed 0, motion violations 0, consistency pass, layout/tables/states pass"


def root():
    return paths.p("design")


def _hit(words, text):
    return [w for w in words if re.search(r"(?<![a-z0-9])%s(?![a-z0-9])" % re.escape(w), text)]


def classify(task):
    text = (task or "").lower()
    pub, sysm = _hit(PUBLIC, text), _hit(SYSTEM, text)
    if pub and sysm:
        mode = "Both: classify each surface"
    elif pub:
        mode = "Public"
    elif sysm:
        mode = "System"
    else:
        mode = "Unclear: decide Public or System before building"
    return mode, pub + sysm


def _part(name):
    rel, why = PARTS[name]
    return {"name": name, "path": os.path.join(root(), rel), "what": why}


def brief(task="", action="build"):
    mode, signals = classify(task)
    refs = REFS.get(mode, ["pick 1-2 from examples"]) + ["shadcn/ui (baseline)"]
    if action == "audit":
        read = ["scorecard", "style", "laws", "hig", "never", "motion", "states"]
        if mode != "Public":
            read[4:4] = ["layout", "tables"]
        steps = ["Open the named screen or path; change nothing.",
                 "Score it with the scorecard: hierarchy, never list, laws, motion, consistency.",
                 "Report the scorecard line and a fix list, highest user impact first."]
    elif action == "tokens":
        read = ["tokens", "style", "examples"]
        steps = ["Install tokens.css into the app's global CSS (Tailwind v4 @theme).",
                 "Map shadcn variables to the tokens; set up next-themes (class, default system).",
                 "Load Inter/Geist + Geist Mono; add the reduced-motion fallback; check contrast in both themes."]
    else:
        read = ["standard", "style", "typography", "laws", "hig", "never", "motion", "scorecard"]
        if mode != "Public":
            read[5:5] = ["layout", "tables", "states"]
        else:
            read[5:5] = ["states"]
        steps = ["1 Classify: state the mode per surface and name the references.",
                 "2 Stack: default stack unless the project has one; reuse existing components first.",
                 "3 Build: style, typography, laws, never list. Light and dark.",
                 "4 Animate: motion principles first, then only the catalog items needed.",
                 "5 Score: end with the scorecard line; fix and re-score until it passes."]
    return {
        "action": action,
        "task": task,
        "mode": mode,
        "mode_signals": signals,
        "references": refs,
        "stack": STACK,
        "steps": steps,
        "read": [_part(n) for n in read],
        "all_parts": sorted(PARTS),
        "gate": GATE,
        "show": "aos design --show <%s>" % "|".join(sorted(PARTS)),
    }


def show(name):
    if name not in PARTS:
        raise KeyError("unknown part %r; one of: %s" % (name, ", ".join(sorted(PARTS))))
    with open(os.path.join(root(), PARTS[name][0]), encoding="utf-8") as fh:
        return fh.read()
