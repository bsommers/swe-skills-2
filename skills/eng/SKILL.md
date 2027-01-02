---
name: eng
description: Use when the user types /eng, with or without a task, a skill name, or a shortcut word, to start a software task or load one swe-skills skill directly.
---

# /eng

A typed shortcut into the library. `using-swe-skills` owns routing; this skill only saves typing and adds the shortcut table below.

## Dispatch

Read the first word of the arguments.

1. **A skill name** (any skill in this library, e.g. `/eng hunting-silent-failures parser`): load that skill and treat the rest as the task.
2. **A shortcut** from the table: load the skill it names and treat the rest as the task.
3. **Anything else**, including free text: load `using-swe-skills` with all the arguments as the task. It sizes the task and picks one to three skills.
4. **No arguments, `help` or `list`**: load `using-swe-skills`, show its skill table, and ask what the user is working on.

Only the first word is matched, and only exactly. "review the auth module" runs the `review` shortcut on "the auth module"; "the review is late" is free text.

## Shortcuts

| Word | Skill |
|---|---|
| `start`, `quickstart`, `setup` | `getting-started` |
| `agent-ready` | `preparing-repos-for-agents` |
| `review` | `running-multi-lens-audits` |
| `swarm` | `running-review-and-qa-swarms` |
| `coordinate` | `coordinating-agent-swarms` |
| `breakit`, `qa` | `writing-adversarial-qa-tests` |
| `perf` | `gating-performance-regressions` |
| `health`, `grade` | `reviewing-repo-health` |
| `docalign` | `auditing-doc-alignment` |
| `uplift` | `planning-grade-a-uplift` |
| `harness`, `tiers` | `routing-work-across-harnesses` |
| `coverage` | `hunting-silent-failures` |
| `desync`, `parity` | `hunting-cross-pipeline-desync` |
| `commit` | `committing-and-releasing-cleanly` |
| `prep-release`, `full-release` | `preparing-full-releases` |
| `pr` | `writing-pull-requests` |
| `issues` | `drafting-issue-reports` |
| `plan` | `planning-with-contracts` |
| `protocol`, `ipc` | `planning-with-contracts` |
| `tdd`, `testcases` | `designing-exhaustive-test-cases` |
| `prove`, `regression` | `designing-exhaustive-test-cases` |
| `debug` | `debugging-across-layers` |
| `size` | `right-sizing-process` |
| `handoff` | `handing-off-sessions` |
| `compact` | `compacting-context-safely` |
| `arch` | `code-architecture-review` |
| `diff` | `pr-review` |
| `refactor` | `refactor-execute` |
| `schema` | `api-contract-audit` |
| `deps` | `dependency-audit` |
| `sbom`, `bom` | `producing-sboms` |
| `cov` | `test-coverage` |
| `tickets` | `github-issues-script` |
| `finops` | `token-finops` |
| `model` | `adaptive-model-routing` |
| `nix` | `nix-environments` |
| `onboard` | `building-installers-and-onboarding` |
| `github`, `coc`, `conduct`, `protect`, `secpolicy`, `vulnreport` | `establishing-github-hygiene` |
| `curate`, `repo-split`, `monorepo` | `curating-github-repos` |
| `security` | `security-best-practices` |
| `secrev`, `egress`, `privilege` | `reviewing-code-security`, `auditing-egress-and-telemetry`, `auditing-privilege-and-writes` |
| `hygiene` | `reviewing-pr-hygiene` |
| `vet`, `safe` | `vetting-unfamiliar-repos` |
| `patterns` | `architecture-best-practices` |
| `driver`, `drivers` | `designing-plugin-contracts` |
| `chain` | `handing-off-sessions` |
| `binaries` | `building-release-binaries` |
| `qa-drive`, `qa-report` | `driving-browsers-for-qa` |
| `ui-sweep`, `ui-check` | `sweeping-web-uis` |
| `build-check`, `bundle` | `checking-web-builds` |
| `docs`, `guide` | `writing-user-guides` |
| `graphics`, `svg` | `rendering-graphic-examples` |
| `showcase`, `neon` | `showcasing-graphics-in-docs` |
| `logo`, `icons` | `designing-logos-and-icons` |
| `pages`, `gh-pages` | `building-github-pages-sites` |
| `tools`, `vms`, `registry` | `using-local-tool-registry` |
| `sandbox`, `cvm` | `running-agents-in-sandboxes` |
| `uifeedback`, `vitefeedback` | `live-ui-feedback` |
| `c4`, `arch-model` | `machine-readable-architecture` |
| `capture`, `reuse-tooling`, `sibling` | `capturing-reusable-tooling` |
| `forge`, `factory` | `building-software-forges` |
| `lessons`, `retro` | `abstracting-lessons-from-sessions` |
| `introspect`, `watch-sessions` | `introspecting-live-agent-sessions` |
| `local-ci`, `ci` | `running-local-ci` |
| `cross`, `macos` | `running-local-ci` |

## Rules

- A shortcut never waives the target skill's confirmations. `/eng commit` uses existing authorization and asks before any uncovered push, merge or tag.
- `/eng security` also follows the companion-pack offer in `using-swe-skills`: offer, show the pinned command, run only on a yes.
- Say which skill loaded and why, in one line.
- Do not restate or extend the router's table here. Add new routes to `using-swe-skills`; add a shortcut only for a word people will type.
