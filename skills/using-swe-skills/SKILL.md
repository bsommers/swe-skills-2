---
name: using-swe-skills
description: Use when starting any software task — building a tool, feature or system, planning or architecting, debugging, reviewing, or shipping — to decide which swe-skills apply and how much process the task deserves.
---

# Using swe-skills

Load **1–3** matching skills, never all. Process skills set *how*; these add domain judgment. The `eng` skill (`/eng <task>`) is a typed shortcut.

## 1. Size the task

| Scale | Signals | Process |
|---|---|---|
| **Tool** | single purpose, one user, ≤ 1 day | 3-line intent, stdlib, happy + failure test |
| **App** | multiple modules, state or UI, days | intent brief, verified tasks, layers |
| **System** | services, agents, or repos; unattended | contracts, ADRs, budgets, audits, checkpoints |

Unsure? `right-sizing-process`.

## 2. Pick skills

| When you… | Load |
|---|---|
| get a fuzzy request | `writing-intent-briefs` |
| write a plan or spec (incl. IPC/daemon state machines) | `planning-with-contracts` |
| new functionality; red-first bugfix; test matrix | `designing-exhaustive-test-cases` |
| cross-OS builds, local CI, save Actions minutes | `running-local-ci` |
| timeout, token cap, batch or pool size | `sizing-limits-from-measurement` |
| pick language, library, runtime | `choosing-tools-and-substrates` |
| discover tools, VMs, analyzers in `~/src` | `using-local-tool-registry` |
| save plan/build helpers; repo index; siblings | `capturing-reusable-tooling` |
| subagent or unattended run, permission prompts slow you down, sandboxed agent | `running-agents-in-cvm` |
| structure multi-stage system | `designing-layered-pipelines` |
| swappable backends/drivers | `designing-plugin-contracts` |
| expose capability across UI, keys, CLI, API, MCP | `designing-uniform-surfaces` |
| external APIs, DBs, HTTP, clock, LLMs; seams | `designing-testable-seams` |
| define or change data shapes | `evolving-schemas-and-contracts` |
| costly-to-reverse decision | `defending-architecture-decisions` |
| grow a big file or function | `managing-complexity-budgets` |
| build ETL, DAGs, graph loads | `designing-data-pipelines` |
| unattended LLM/agent loop | `building-unattended-agent-loops` |
| feed LLM output into a decision | `grounding-ai-outputs` |
| integrate TypeSafe System One / Jev models | `typesafe-ai` |
| start a new repo | `scaffolding-new-projects` |
| GitHub CoC/CONTRIBUTING, protection, hygiene | `establishing-github-hygiene` |
| write a CLI or script | `building-small-cli-tools` |
| installer, `init`, or next-step CLI guide | `building-installers-and-onboarding` |
| emit code/config from a model | `building-code-generators` |
| parse or scrape text/HTML | `parsing-untrusted-text-robustly` |
| touch shell, SQL, paths, secrets, sandboxes | `hardening-trust-boundaries` |
| CI workflows, pin actions, dep gates | `hardening-ci-workflows` |
| size/count from untrusted input; capped lists | `bounding-untrusted-resource-use` |
| signal PID from pid/lock file; daemon control | `controlling-processes-safely` |
| wait/poll handler in request/serve loop | `keeping-event-loops-responsive` |
| auth, sessions, crypto, input, exploits | `security-best-practices` |
| security-review diff (egress, writes/privilege) | `reviewing-code-security`, `auditing-egress-and-telemetry`, `auditing-privilege-and-writes` |
| unfamiliar repo: understand & check safety | `vetting-unfamiliar-repos` |
| flaky or churning output | `engineering-for-determinism` |
| decouple domain logic, set module boundaries | `architecture-best-practices` |
| reproducible dev envs or Nix flakes | `nix-environments` |
| decide what "done" means | `layered-verification-gates` |
| browser QA plan with recorded evidence | `driving-browsers-for-qa` |
| untested code hides bugs | `hunting-silent-failures` |
| preview/export/wire/cache desync or parity drift | `hunting-cross-pipeline-desync` |
| failure ignores fixes | `debugging-across-layers` |
| face dozens of failures | `clustering-failures-by-root-cause` |
| build or trust a benchmark | `building-trustworthy-benchmarks` |
| report a number or status | `making-verifiable-claims` |
| delegate to subagents | `orchestrating-subagents` |
| audit in depth | `running-multi-lens-audits` |
| review repo, grade it, plan A+ milestones | `reviewing-repo-health`, `planning-grade-a-uplift` |
| check docs/plans vs code and each other | `auditing-doc-alignment` |
| one workflow across several harnesses | `routing-work-across-harnesses` |
| run unattended for hours | `supervising-autonomous-sessions` |
| pause, resume, hand off | `handing-off-sessions` |
| context filling up; compact or clear | `compacting-context-safely` |
| write CLAUDE.md/AGENTS.md/rules | `writing-agent-context-files` |
| user guides, README, arch, purpose | `writing-user-guides` |
| render diagrams / showcase graphics | `rendering-graphic-examples`, `showcasing-graphics-in-docs` |
| project logo, banner, or SVG/PNG icons | `designing-logos-and-icons` |
| GitHub Pages site in `docs/` | `building-github-pages-sites` |
| change documented behavior | `keeping-docs-in-sync` |
| hardcode paths or env assumptions | `keeping-repos-portable` |
| architecture & code audit with Graphify/AST | `code-architecture-review` |
| review PR/diff, bundling, contributor reply | `pr-review`, `reviewing-pr-hygiene` |
| execute refactoring with green tests | `refactor-execute` |
| OpenAPI/GraphQL/DTO schema drift | `api-contract-audit` |
| packages for CVEs and licenses | `dependency-audit` |
| produce or refresh an SBOM | `producing-sboms` |
| test coverage and close testing gaps | `test-coverage` |
| reviewable batch issue script | `github-issues-script` |
| forecast, track, budget tokens / USD | `token-finops` |
| select/switch models; save tokens | `adaptive-model-routing` |
| bugs or findings as issues | `drafting-issue-reports` |
| turn issues or branch into a PR | `writing-pull-requests` |
| commit, push, tag | `committing-and-releasing-cleanly` |
| SemVer, changelog, publish release | `release` |
| build, package, upload release binaries | `building-release-binaries` |

## Companion packs

`companions.json` lists optional packs (today: security-skills). If triggers match and no `detect` path exists, offer once: install? Show the pinned command; run only on explicit yes. If detected, route to the pack. A no is final for the session.

## Rules

- Announce loaded skills and why in one line.
- **Bounded active set:** ≤3 skills in context (each replays tokens every turn).
- **Phase-transition eviction:** plan → build → ship: keep only active-phase skills (`compacting-context-safely`).
- Missing from `~/.claude/skills/`? Read `skills/<skill-name>/SKILL.md` directly.
- Skip steps that cost more than the risk they remove.
- Default to **git and GitHub** (`gh`) unless the project uses another host.
- User instructions and project context files override this library.
