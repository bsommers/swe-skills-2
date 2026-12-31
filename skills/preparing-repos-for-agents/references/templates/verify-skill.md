---
name: verify
description: Verify a change to {{project}} end to end before calling it done. Use after editing code, config or tests, before a commit or PR, or when asked whether something works.
---

# Verify a change

Passing tests are necessary, not sufficient: also use the thing you changed and look at the result.

## 1. Set up (fresh checkout or worktree only)

FILL-IN: the exact install or build commands, or "Nothing to install."

## 2. Run the gate

Found in this repository; run each one, then keep, order or replace them:

```bash
{{commands}}
```

FILL-IN: the quick command to use while iterating, and what the full gate leaves out.

Never skip or loosen a test to get a pass.

## 3. Use what you changed

| Changed | Do this |
|---|---|
| FILL-IN: an area of the code | a command or action, and what a correct result looks like |

Use throwaway data and a free port, never the owner's real data or running instance.

## Traps

FILL-IN: known flakes, real services, slow or order-dependent steps, or "None known."

## Report

Give the counts, what you used by hand and what you saw, and anything you did not run.
