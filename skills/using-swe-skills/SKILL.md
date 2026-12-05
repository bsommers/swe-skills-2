---
name: using-swe-skills
description: Use when starting any software task — building a tool, feature or system, planning or architecting, debugging, reviewing, or shipping — to decide which swe-skills apply and how much process the task deserves.
---

# Using swe-skills

Load **one to three** skills that match the task, never all of them. Process skills (brainstorming, TDD, debugging, review) set the *how*; these skills add domain judgment. The `eng` skill (`/eng <task>`) is a typed shortcut into this router.

## 1. Size the task

| Scale | Signals | Process |
|---|---|---|
| **Tool** | one purpose, one user, ≤ a day | 3-line intent, stdlib, one happy + one failure test |
| **App** | several modules, state or UI, days | intent brief, tasks with verify commands, layers |
| **System** | many services/agents/repos, unattended | contracts, ADRs, budgets, audits, checkpoints |

Unsure? `right-sizing-process`.

## 2. Pick skills

| When you… | Load |
|---|---|
| get a fuzzy request | `writing-intent-briefs` |
| write a plan or spec (incl. IPC/daemon state machines) | `planning-with-contracts` |
| build new functionality; prove a bugfix red-first; pre-build test matrix | `designing-exhaustive-test-cases` |
| verify cross-platform builds, run CI locally, save Actions minutes | `running-local-ci` |
| set a timeout, token cap, batch or pool size | `sizing-limits-from-measurement` |
| pick a language, library, runtime | `choosing-tools-and-substrates` |
| discover local tools, VM sandboxes, analyzers in `~/src` | `using-local-tool-registry` |
| structure a multi-stage system | `designing-layered-pipelines` |
| support swappable backends/drivers | `designing-plugin-contracts` |
| expose a capability across UI, keys, CLI, API, MCP | `designing-uniform-surfaces` |
| call APIs, DBs, HTTP, clock, LLMs; testable seams | `designing-testable-seams` |
| define or change data shapes | `evolving-schemas-and-contracts` |
| make a costly-to-reverse decision | `defending-architecture-decisions` |
| grow a big file or function | `managing-complexity-budgets` |
| build ETL, DAGs, graph loads | `designing-data-pipelines` |
| build an unattended LLM/agent loop | `building-unattended-agent-loops` |
| feed LLM output into a decision | `grounding-ai-outputs` |
| integrate TypeSafe System One / Jev decision models | `typesafe-ai` |
| start a new repo | `scaffolding-new-projects` |
| GitHub CoC/CONTRIBUTING, branch protection, repo hygiene | `establishing-github-hygiene` |
| write a CLI or script | `building-small-cli-tools` |
| build an installer, `init`, or next-step CLI guide | `building-installers-and-onboarding` |
| emit code/config from a model | `building-code-generators` |
| parse or scrape text/HTML | `parsing-untrusted-text-robustly` |
| touch shell, SQL, paths, secrets, sandboxes | `hardening-trust-boundaries` |
| write/review CI workflows, pin actions, dep gates | `hardening-ci-workflows` |
| size or count from untrusted input; capped lists | `bounding-untrusted-resource-use` |
| signal a PID from a pid/lock file; daemon control | `controlling-processes-safely` |
| add a wait/poll handler to a request/serve loop | `keeping-event-loops-responsive` |
| handle auth, sessions, crypto, input, exploits | `security-best-practices` |
| security-review a diff: telemetry/egress, writes/privilege | `reviewing-code-security`, `auditing-egress-and-telemetry`, `auditing-privilege-and-writes` |
| understand an unfamiliar repo and check if it is safe to run | `vetting-unfamiliar-repos` |
| see flaky or churning output | `engineering-for-determinism` |
| decouple business logic, set module boundaries | `architecture-best-practices` |
| configure reproducible dev envs or Nix flakes | `nix-environments` |
| decide what "done" means | `layered-verification-gates` |
| automate browser QA plan with recorded evidence | `driving-browsers-for-qa` |
| suspect untested code hides bugs | `hunting-silent-failures` |
| suspect preview, export, wire, or cache stages disagree, or audit reference-tool parity | `hunting-cross-pipeline-desync` |
| hit a failure that ignores fixes | `debugging-across-layers` |
| face dozens of failures | `clustering-failures-by-root-cause` |
| build or trust a benchmark | `building-trustworthy-benchmarks` |
| report a number or status | `making-verifiable-claims` |
| delegate to subagents | `orchestrating-subagents` |
| audit in depth | `running-multi-lens-audits` |
| review a whole repo, grade it, plan A+ and milestones | `reviewing-repo-health`, `planning-grade-a-uplift` |
| check docs and plans against code and each other | `auditing-doc-alignment` |
| run one workflow across several harnesses | `routing-work-across-harnesses` |
| run unattended for hours | `supervising-autonomous-sessions` |
| pause, resume, hand off | `handing-off-sessions` |
| context filling up; compact or clear | `compacting-context-safely` |
| write CLAUDE.md/AGENTS.md/rules | `writing-agent-context-files` |
| write/refresh user guides, README, arch, purpose | `writing-user-guides` |
| render diagrams / showcase graphics | `rendering-graphic-examples`, `showcasing-graphics-in-docs` |
| design project logo, banner, or SVG/PNG icons | `designing-logos-and-icons` |
| build a GitHub Pages site in `docs/` | `building-github-pages-sites` |
| change documented behavior | `keeping-docs-in-sync` |
| hardcode paths or env assumptions | `keeping-repos-portable` |
| audit architecture & code with Graphify/AST | `code-architecture-review` |
| review a PR, branch diff, or staged changes; PR size, bundling, contributor reply | `pr-review`, `reviewing-pr-hygiene` |
| execute refactoring plan safely with green tests | `refactor-execute` |
| audit OpenAPI/GraphQL/DTO schema drift | `api-contract-audit` |
| audit packages for CVEs and licenses | `dependency-audit` |
| produce or refresh an SBOM | `producing-sboms` |
| measure test coverage and close testing gaps | `test-coverage` |
| generate reviewable batch issue script | `github-issues-script` |
| forecast, track, budget tokens / USD spend | `token-finops` |
| select/switch models dynamically; save tokens | `adaptive-model-routing` |
| write up bugs or findings as issues | `drafting-issue-reports` |
| turn issues or a branch into a PR | `writing-pull-requests` |
| commit, push, tag | `committing-and-releasing-cleanly` |
| calculate SemVer, changelog, publish a release | `release` |
| build, package, upload release binaries | `building-release-binaries` |

## Companion packs

`companions.json` lists optional packs outside this library (today: security-skills). When the task matches a pack's `triggers` and none of its `detect` paths exist, say once per session: "The security-skills pack (not installed) adds scan and remediate skills. Install it? `<install command>`". Show the pinned command; run only after an explicit yes, never on your own. If a `detect` path exists, route to the pack's skills instead. A no is final for the session.

## Rules

- Announce loaded skills and why in one line.
- **Bounded active set:** At most 1–3 skills in context (each replays tokens every turn).
- **Phase-transition eviction:** Between plan → build → ship, follow `compacting-context-safely` and keep only active-phase skills.
- Missing from `~/.claude/skills/`? Read `skills/<skill-name>/SKILL.md` directly.
- Skip steps that cost more than the risk they remove.
- Default to **git and GitHub** (`gh` CLI) unless the project uses another host.
- User instructions and project context files override this library.
