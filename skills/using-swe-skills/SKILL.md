---
name: using-swe-skills
description: Use when starting any software task — building a tool, feature or system, planning or architecting, debugging, reviewing, or shipping — to decide which swe-skills apply and how much process the task deserves.
---

# Using swe-skills

Load **1–3** matching skills. Use `eng` (`/eng <task>`) for shortcuts.

## 1. Size the task

| Scale | Signals | Process |
|---|---|---|
| **Tool** | 1 purpose, 1 user, ≤ 1 day | 3-line intent, stdlib, smoke + fail test |
| **App** | multi-module, state/UI, days | intent brief, verified tasks, layers |
| **System** | services, agents, or repos; unattended | contracts, ADRs, budgets, audits, checkpoints |

Unsure? `right-sizing-process`.

## 2. Pick skills

| When you… | Load |
|---|---|
| just cloned a repo; bootstrap & first run | `getting-started` |
| get a fuzzy request | `writing-intent-briefs` |
| write a plan or spec (IPC/daemon state machines) | `planning-with-contracts` |
| new features; red-first bugfix; test matrix | `designing-exhaustive-test-cases` |
| cross-OS builds, local CI, save minutes | `running-local-ci` |
| timeout, token cap, batch or pool size | `sizing-limits-from-measurement` |
| pick language, library, runtime | `choosing-tools-and-substrates` |
| discover local tools, VMs, and analyzers | `using-local-tool-registry` |
| save plan/build helpers; repo index; siblings | `capturing-reusable-tooling` |
| test a tool or skill change | `testing-workflow-improvements` |
| subagent or unattended run in sandbox | `running-agents-in-sandboxes` |
| structure multi-stage system | `designing-layered-pipelines` |
| swappable backends/drivers | `designing-plugin-contracts` |
| expose capability on UI, keys, CLI, API, MCP | `designing-uniform-surfaces` |
| external APIs, DBs, HTTP, clock, LLMs; seams | `designing-testable-seams` |
| define or change data shapes | `evolving-schemas-and-contracts` |
| costly-to-reverse decision | `defending-architecture-decisions` |
| grow a big file or function | `managing-complexity-budgets` |
| build ETL, DAGs, graph loads | `designing-data-pipelines` |
| unattended LLM/agent loop | `building-unattended-agent-loops` |
| feed LLM output into a decision | `grounding-ai-outputs` |
| start a new repo | `scaffolding-new-projects`, `bootstrapping-new-repos` |
| make a repo agent-ready | `preparing-repos-for-agents` |
| GitHub CoC/CONTRIBUTING, protection, hygiene | `establishing-github-hygiene` |
| create, split, or curate GitHub repos | `curating-github-repos` |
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
| machine-readable C4/Structurizr/JSON architecture | `machine-readable-architecture` |
| live dashboards, stale panels | `building-live-dashboards` |
| live Vite UI preview with comment inbox | `live-ui-feedback` |
| reproducible dev envs or Nix flakes | `nix-environments` |
| decide what "done" means | `layered-verification-gates` |
| browser QA plan with recorded evidence | `driving-browsers-for-qa` |
| check a whole web UI, no test plan | `sweeping-web-uis` |
| build a content forge or factory | `building-software-forges` |
| turn a session into rules or a skill | `abstracting-lessons-from-sessions` |
| watch live sessions | `introspecting-live-agent-sessions` |
| normalize exports | `materializing-chat-exports` |
| check a front end's dist/ before it ships | `checking-web-builds` |
| untested code hides bugs | `hunting-silent-failures` |
| QA shipped code: tests that try to break it | `writing-adversarial-qa-tests` |
| preview/export/wire/cache desync or parity drift | `hunting-cross-pipeline-desync` |
| failure ignores fixes | `debugging-across-layers` |
| face dozens of failures | `clustering-failures-by-root-cause` |
| build or trust a benchmark | `building-trustworthy-benchmarks` |
| perf tier, latency/memory budgets in a gate | `gating-performance-regressions` |
| report a number or status | `making-verifiable-claims` |
| delegate to subagents | `orchestrating-subagents` |
| audit in depth | `running-multi-lens-audits` |
| review + test a codebase with agents | `running-review-and-qa-swarms`, `coordinating-agent-swarms` |
| review repo, grade, A+ milestones | `reviewing-repo-health`, `planning-grade-a-uplift` |
| check docs/plans vs code and each other | `auditing-doc-alignment` |
| one workflow across harnesses | `routing-work-across-harnesses` |
| run unattended for hours; no "continue" prompts | `supervising-autonomous-sessions`, `running-standing-order-loops` |
| pause, resume, hand off | `handing-off-sessions` |
| context full; compact or clear | `compacting-context-safely` |
| write CLAUDE.md/AGENTS.md/rules | `writing-agent-context-files` |
| user guides, README, arch, purpose | `writing-user-guides` |
| render diagrams / showcase graphics | `rendering-graphic-examples`, `showcasing-graphics-in-docs` |
| project logo, banner, SVG/PNG icons | `designing-logos-and-icons` |
| GitHub Pages site in `docs/` | `building-github-pages-sites` |
| change documented behavior | `keeping-docs-in-sync` |
| hardcode paths or env assumptions | `keeping-repos-portable` |
| architecture & code audit (AST / dependency graph) | `code-architecture-review` |
| review PR/diff, bundling, reply | `pr-review`, `reviewing-pr-hygiene` |
| refactor safely with green tests | `refactor-execute` |
| OpenAPI/GraphQL/DTO schema drift | `api-contract-audit` |
| package CVEs and licenses | `dependency-audit` |
| produce or refresh SBOM | `producing-sboms` |
| test coverage and gaps | `test-coverage` |
| batch issue creation script | `github-issues-script` |
| forecast, track, budget tokens / USD | `token-finops` |
| select/switch models; save tokens | `adaptive-model-routing` |
| bugs or findings as issues | `drafting-issue-reports` |
| turn issues or branch into PR | `writing-pull-requests` |
| commit/push, PR-review/merge, tag | `committing-and-releasing-cleanly` |
| full release prep: map, audit, docs, tests | `preparing-full-releases` |
| SemVer, changelog, publish release | `release` |
| build, package, upload binaries | `building-release-binaries` |

## Companion packs

`companions.json` lists optional packs (today: security-skills, typesafe-ai). If triggers match and no `detect` path exists, offer once with pinned install command; run only on explicit yes. If detected, route to the pack. No is final for this session.

## Rules

- Announce loaded skills and why in one line.
- **Bounded active set:** ≤3 skills (replayed every turn).
- **Phase eviction:** keep only active-phase skills (`compacting-context-safely`).
- Missing from `~/.claude/skills/`? Read `skills/<skill-name>/SKILL.md` directly.
- Skip steps that cost more than the risk they remove.
- Default to **git and GitHub** (`gh`) unless the project uses another host.
- User instructions and project context files override this library.
