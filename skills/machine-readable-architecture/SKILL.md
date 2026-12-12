---
name: machine-readable-architecture
description: Use when recording a system's structure so agents, humans, and tools can share one architecture; when choosing C4, Structurizr, or a JSON model; or when prose diagrams and the code have started to disagree.
---

# Machine-readable architecture

## Overview

Store structure in a C4 model the repo can validate. Prose and pictures point at that model. They do not become a second source of truth.

## Standard

Use the C4 model: person, software system, container, component. It is the lightest model that still has layers and extension points.

Structurizr DSL is the interchange format other architecture tools import. Keep a JSON workspace next to it when agents must read the model with no JVM. The JSON file is canonical. The DSL is a projection of the same elements and relationships.

Do not adopt ArchiMate or SysML unless a compliance contract names them.

## Files

```
architecture/README.md          why this model, and which file wins
architecture/model.schema.json  JSON Schema for the workspace
architecture/model.json         canonical C4 elements and relationships
architecture/workspace.dsl      Structurizr projection
```

Each element has `status`: `running` or `specified`. A specified element is a contract, not a claim that the binary does it.

`path` on a component is a file that exists. A relationship names ids that exist in the model.

## When you change structure

1. Edit `model.json`.
2. Update `workspace.dsl` so the ids match.
3. Update the prose architecture page so it does not describe a removed component.
4. Validate the JSON against the schema before calling the architecture done.

## Common mistakes

- A diagram that adds a service the model does not list.
- Two prose pages that disagree, with no model to check.
- Marking a planned HTTP server or collector as `running`.
