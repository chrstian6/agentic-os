---
name: shared/codebase-graph
description: When a graphify knowledge graph of the project exists, answer what-calls, what-depends-on, data-flow and architecture questions from it before grepping - then confirm each answer in the file it names. Never build the graph unasked.
agents: [orchestrator, analyst, builder, repairer, reviewer]
domains: [codebase-graph]
triggers: [what calls, who calls, caller of, callers of, every caller, what imports, who imports, which files import, which files depend, which files use, what depends on, dependents of, where is it defined, is defined, data flow, architecture of, connects to, connect to, knowledge graph, graphify, graph.json, code graph, call graph, dependency graph]
dependencies: [shared/evidence]
conflicts: []
priority: 6
version: 1.0.0
---

# Codebase graph

## When it applies

A `graphify-out/graph.json` exists in the project. With no graph, this skill does nothing:
search the code as usual. Do not install graphify or build a graph to answer a question.

Run graphify from the folder that holds `graphify-out/`: the CLI looks for it in the current
folder. In a monorepo a package can have its own `graphify-out/`, and that graph covers only
that package.

## Query before grep

For "what calls X", "what depends on X", "how does A reach B" or an architecture question,
ask the graph first. It is cheaper than reading files:

```
graphify query "<question>"          # scoped subgraph for a plain question (--dfs to trace one path)
graphify path "<A>" "<B>"            # shortest path between two things
graphify explain "<node>"            # one node: source file, line, every connection
```

`graphify query "<question>" --budget 1500` caps the answer. If the `graphify` command is
missing, say so and fall back to search; do not install it.

## A graph answer is a lead, not a fact

- Read the file at the line the graph names before you rely on it, quote it, or edit it.
- An edge tagged `INFERRED` is resolved by graphify, not read from the source. `AMBIGUOUS`
  is a guess graphify flagged: never rely on it without the file. An `EXTRACTED` edge was in
  the source when the graph was built, which may be older than the code. A path is as strong
  as its weakest hop.
- A missing node, a missing edge or a zero-hit answer never proves absence: `query` matches
  words, not meaning, and the graph can be stale. Grep before you say a caller or file does
  not exist.
- Report what the graph said and what the file confirmed, separately.

## Never build or rebuild the graph unasked

Building reads the whole project and can take minutes; the docs pass uses a model. Only
the owner starts `/graphify .` or `/graphify . --update`. The session start note says when
the graph is older than the checkout; when the answer matters, say so and ask. Do not
commit `graphify-out/`; if git does not ignore it, tell the owner.
