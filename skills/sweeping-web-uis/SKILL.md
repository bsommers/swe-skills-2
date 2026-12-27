---
name: sweeping-web-uis
description: Use when checking a whole web UI for faults without a written test plan, after changing a front end's layout, theme or components, before calling a UI finished, or when asked to test everything in the browser, find broken pages or controls, or audit accessibility, keyboard use and responsive layout.
---

# Sweeping Web UIs

## Overview

A screenshot shows one state of one page. A sweep opens every page at several sizes in a real browser, operates the controls, and lists what broke. It finds general faults; it cannot know what the app is *meant* to do, so pair it with a few behaviour tests.

## Run it

```bash
npm ci --prefix ${SKILL_DIR}/scripts        # once; uses the installed Chrome, no browser download
node ${SKILL_DIR}/scripts/ui-sweep.mjs http://127.0.0.1:3000/ --explore
```

Read the printed findings, then look at the screenshots in `ui-sweep-report/report.html`. Exit code: 0 clean, 1 findings, 2 could not run. `--help` lists the options.

| Check | Finds |
|---|---|
| errors | uncaught exceptions, console errors, failed and 4xx/5xx requests |
| layout | sideways scrolling, broken images, blank pages, at phone, tablet and desktop size |
| accessibility | axe WCAG A and AA rules, light and dark |
| keyboard | focus traps, focus on hidden elements, no visible focus style |
| `--explore` | controls that throw, are covered, do nothing, break the layout, or open a dialog Escape cannot close |

## Rules

1. **Sweep only what you may touch.** `--explore` clicks things. It is limited to loopback hosts; `--allow-remote` needs the site owner's permission.
2. **Know the limits of its safety.** It skips controls named like "Delete" or "Pay", submit buttons and password fields, and blocks non-GET requests and WebSocket messages. A GET that changes data, or a delete icon with no label, still gets through. Prefer a throwaway data set.
3. **Read "Not covered".** Skipped controls and unvisited pages are listed there. Report them; do not call the UI fully checked.
4. **Look at the screenshots yourself.** Ugly, clipped or overlapping text can pass every rule.
5. **Fix findings, or accept them with a reason.** `--allow FILE` takes `[{"check", "match", "reason"}]`. Never lower `--fail-on` to get a pass.
6. **Treat `no-effect` as a question.** Clicking the selected tab correctly does nothing.

## Then test behaviour

Write a small Playwright suite for what only this app does: play moves the clock, search narrows the list, a failed load can be retried. Use `driving-browsers-for-qa` for its layout. Lessons that cost time:

- **Give the runner its own server, port and data**, never the one a person is using. Set `globalTimeout`: killing the runner from outside can leave its server holding the port.
- **Run the accessibility check in every theme, with something selected.** Muted text that passes on a plain panel can fail on a tinted selected row.
- **Find a `<select>` by role and name.** With a wrapping `<label>`, an exact label match also compares the option text.
- **When many tests time out together, suspect the shared locator** before the app.
- Fail each test on any page error, console error or failed request, using an automatic fixture.

## Common mistakes

- Checking only that elements exist.
- Sweeping the first screen only, or only in the default theme.
- Leaving the probe script in a temp folder (`capturing-reusable-tooling`).
- Skipping the shipped files: check those with `checking-web-builds`.
