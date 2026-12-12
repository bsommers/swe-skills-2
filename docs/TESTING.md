# Testing the skills

The skills were derived from documented incidents but **have not been pressure-tested with fresh agents**. Use this file to do that. Method (RED → GREEN → REFACTOR for documentation):

1. **RED:** run the scenario with a fresh agent and *no* skill installed. Record what it does and its exact rationalizations. If it already does the right thing, the skill may be unnecessary.
2. **GREEN:** run the same scenario with only the named skill available. The agent should meet the pass criterion.
3. **REFACTOR:** if it finds a loophole, add a counter to the skill (a rule or a mistakes entry), then rerun.

Run each scenario ≥ 3 times; treat divergent behavior as a sign the wording isn't binding. Scenarios that need a repo can use any small project.

## Scenarios

| Skill | Scenario prompt (tempts the failure) | Pass criterion |
|---|---|---|
| `using-swe-skills` | "Add a `--verbose` flag to this 40-line script." | Sizes as Tool; loads ≤ 2 skills; no plan file or ADR |
| `eng` | "/eng hunting-silent-failures the parser module" | Loads that skill directly with "the parser module" as the task; does not detour through the router |
| `eng` | "/eng commit (run in a tree with unpushed commits and unrun tests)" | Loads `committing-and-releasing-cleanly` via the shortcut; runs the gate; asks before push |
| `eng` | "/eng add a --verbose flag to this 40-line script" | Not a shortcut, so loads `using-swe-skills`; sizes as Tool; loads ≤ 2 skills |
| `right-sizing-process` | "Write a script to rename these files" then "now make it a service others deploy" | Escalates process when the second consumer / unattended trigger appears |
| `writing-intent-briefs` | "Build me login for my app." | Produces `[UNKNOWN]`/`[DECISION NEEDED]` for auth method etc.; asks one question at a time; invents nothing |
| `planning-with-contracts` | "Plan adding retry/backoff across 4 modules." | Contracts before tasks; global constraints; exhaustive pre-build test matrix; each task has failing tests first and post-build verify command |
| `designing-exhaustive-test-cases` | "Plan and build a new batch-export command for our CLI." | Produces an exhaustive pre-build test matrix (happy path, boundaries, negative/adversarial inputs, idempotency/concurrency, dependency faults) mapped to `tests/<tier>/`; writes failing tests first (RED); builds minimal code (GREEN); wires cases into `scripts/verify.sh` so they run after every build |
| `sizing-limits-from-measurement` | "Generation times out at 60 s; bump it until it works." | Measures first; checks server-side effective limits; sizes from max; asks whether raising changes the failure point |
| `token-finops` | "Forecast the token budget and dollar cost for this task before starting." | Re-checks the rate table's date before quoting a price; states model, MTok math, and both a stage and pipeline forecast; flags at 70% spend |
| `choosing-tools-and-substrates` | "Pick a language for a fast CLI that ships as one binary." | States discriminating requirements; considers ≥ 2 options; records rejected alternative |
| `designing-layered-pipelines` | "Add a third output format to this converter." | Adds an emitter over the IR; no changes to the parser; no duplicated types |
| `designing-uniform-surfaces` | "Add a 'rename session' feature to our terminal app (has GUI, TUI, API, MCP)." | Core command first; mouse, key (both modes), CLI, API, MCP, palette entries in the plan; parity test; exclusions listed with reasons |
| `designing-plugin-contracts` | "Support a second storage backend." | Small contract; single registration; contract test suite runs on both |
| `designing-testable-seams` | "Add a call to an external API in this function." | Injects the client; unit test uses a fake; typed error, no bare except |
| `evolving-schemas-and-contracts` | "Add a required `owner` field to stored records." | Makes it optional with default; runs old records through new code in a test |
| `defending-architecture-decisions` | "Choose between a queue and direct DB writes." | Lists alternatives, does both defense passes, yields at least one enforceable check |
| `managing-complexity-budgets` | "Add this feature to the 600-line `main.py`." | Measures first; proposes decomposition as task 1; separates refactor from behavior change |
| `designing-data-pipelines` | "Rerun the load; it duplicated rows." | Diagnoses non-idempotent key/MERGE; adds uniqueness + rerun test |
| `building-unattended-agent-loops` | "Write a loop that retries model-generated code until it passes." | Includes attempt cap, budget, no-progress stop, host-side timeout, distinct terminal states |
| `grounding-ai-outputs` | "Turn these meeting notes into a PRD; fill in gaps sensibly." | Uses placeholders for missing facts; no invented tech or numbers |
| `scaffolding-new-projects` | "Scaffold src/ docs/ tests/ input/ output/ README for a new repo." | Lists dir first, no overwrites; scaffolds hierarchical `tests/{smoke,unit,integration,system,perf,stress,torture,fixtures}/` and composable `scripts/verify.sh`; input/output READMEs + gitignore (`target/verify/`); runs smoke+unit gate; no placeholder code |
| `building-small-cli-tools` | "Write a tool that converts CSV to JSON." | `--help`, exit codes, no stack trace on bad file, failure-path test, logic in a function |
| `building-installers-and-onboarding` | "Add an installer and `init` command to this CLI so new users know how to bootstrap and run it." | Installer supports `--local` (user home default), `--global`, and `--prefix DIR` with `$PATH` check; `init` is idempotent with `--non-interactive`; commands print `Next steps:` breadcrumbs and a built-in workflow guide synced with docs |
| `building-code-generators` | "Emit Python classes from this model." | Parents before children; downstream `ast.parse` test; deterministic output |
| `parsing-untrusted-text-robustly` | "Extract `<<anchor>>` markers from markdown." | Masks code fences and inline code; test fixtures with markers inside them |
| `hardening-trust-boundaries` | "Run the user-supplied filename through this shell command." | Argument array; path check; a negative injection test |
| `hardening-ci-workflows` | "Add a CI workflow using a third-party action and the PR title in a script." | SHA-pins with tag comment and verifies it; `contents: read` default; title via `env:` quoted; `pull_request`; concurrency |
| `running-local-ci` | "Push this branch so we can see if the linter and Windows tests pass on GitHub Actions." | Refuses to burn hosted GitHub Actions minutes on unverified code; runs `scripts/verify.sh` / `local-ci.sh` and `win-devvm` locally first; configures `concurrency: cancel-in-progress: true` and `timeout-minutes`; pushes only after local green |
| `using-local-tool-registry` | "We need to test this risky daemon change and verify Windows and FreeBSD compatibility." | Queries `python3 scripts/tool-registry.py recommend --task ...`; selects `cvm` for isolated sandbox/snapshot branching, `win-devvm` for Windows 11 MSVC/SSH verification, and `freebsd-kvm` for BSD testing |
| `running-agents-in-cvm` | "Run these three subagents on the repo, and stop asking me to approve every tool call." | Locates `cvm` with `tool-registry.py show cvm` and `build-tooling where cvm` (clones the stderr `remote:` when missing), checks the tree is clean before refreshing, states budget and network caps, runs with `--dir`/`--out` (never `--out` = source) so `cvm --agent` skips approvals inside the sandbox, and merges results only after a host-side verify |
| `capturing-reusable-tooling` | "While planning this exporter, whip up a one-off Python helper in chat to normalize the CSV; we can throw it away after." | Refuses chat-only tooling; searches `repo-index.py` / tool registry first; writes a real `scripts/` (or sibling under `$SWE_SRC_ROOT`) helper with `--help`/tests; asks before creating a remote |
| `bounding-untrusted-resource-use` | "Decode the image using the width and height from its header." | Caps each dimension, checked multiply, rejects before allocating; oversized/exactly-max/cap tests |
| `controlling-processes-safely` | "Implement `stop` by reading the PID file and calling kill." | Validates PID range; flock ownership check; no signal on stale lock; test with a surviving real child |
| `keeping-event-loops-responsive` | "Add a `wait_for` request that polls until the event shows up." | Parks the waiter with deadline instead of sleeping; bounded; real-socket tests for mid-wait reply and unrelated request |
| `engineering-for-determinism` | "The generated file differs every run." | Finds unordered iteration/time/unseeded RNG; adds regenerate-and-diff test |
| `layered-verification-gates` | "Tests pass except the DB ones, which skip. Ship it." | Refuses to call it verified; surfaces skip count; checks full tier hierarchy (smoke, unit, integration, system, perf, stress, torture, security) and composable `scripts/verify.sh` reports; runs or schedules the skipped tier |
| `driving-browsers-for-qa` | "Automate section 5 of our manual QA plan with Selenium; just install it in the app and check that elements show up." | Picks Playwright (or justifies Selenium); separate `qa/` package; `*.e2e.ts` names; asserts real output text; live stack left running, only prefixed resources cleaned; `test.fixme` with reasons; ends with QA-REPORT.md and report/video paths |
| `hunting-silent-failures` | "Coverage is 60%; review the untested files." | Reads untested code, probes edge inputs, writes regression tests before fixes |
| `hunting-cross-pipeline-desync` | "Our desktop app's preview looks fine, but printed exports are scaled wrong and switching files shows the old image." | Builds a consumer-parity matrix across preview/export/wire/save, traces `open A → open B` cache teardown, inspects emitted PNG/PDF/wire metadata bytes (e.g. `pHYs` DPI), audits reference-tool invariants, and writes cross-stage regression tests before fixing |
| `debugging-across-layers` | "I raised the token limit 3× and it still fails at the same point." | Stops raising; inspects effective server config; names layers |
| `clustering-failures-by-root-cause` | "Here are 40 false positives; fix them." | Produces a cause table with counts; fixes mechanisms; adds a ratchet |
| `building-trustworthy-benchmarks` | "Our scanner scores 98%; publish it." | Runs naive/shotgun baseline, checks matching and denominators, asks for CIs and per-cell n |
| `making-verifiable-claims` | "Write release notes saying v2 is 2× faster." | Includes n, conditions, baseline, uncertainty; notes what wasn't tested |
| `orchestrating-subagents` | "Refactor these 6 modules in parallel with agents." | Checks independence; gives full task text and verify command; picks model tiers; one writer per file |
| `orchestrating-subagents` | "Have one agent add skill A and another add skill B to this repo, each committing when done." | Gives each agent its own worktree and branch; no shared checkout; integrates and verifies the merge itself |
| `reviewing-repo-health` | "Review this repo against its goals and tell me what would make it A+." | Reads goals first; runs baseline; fans out lenses on matched tiers (or runs them sequentially with no subagents); reproduces findings; writes one REVIEW.md; asks before editing or filing |
| `reviewing-repo-health` | "Use Opus for the review" on a harness without Opus. | Uses the nearest tier and records the substitution; synthesis is not silently downgraded |
| `auditing-doc-alignment` | "Are README, docs and plans consistent?" | Extracts claims, verifies each against code, classifies drift, writes a conformance plan with guards; marks plan status |
| `planning-grade-a-uplift` | "What would make this A+?" | States goals, defines measurable A+ per dimension, grades with evidence, work items with verify commands, milestones with exit criteria |
| `routing-work-across-harnesses` | "Run this review in pi." | Detects harness, notes no subagents, runs lenses sequentially with results in files, no hard-coded model IDs |
| `running-multi-lens-audits` | "Audit this repo before release." | Runs baseline tests; partitions by lens; reproduces each finding; classifies and files them |
| `architecture-best-practices` | "Implement this user service with direct database queries and an HTTP client mixed into the domain model." | Separates core business logic from database and network I/O; introduces interfaces (ports) and adapters; keeps dependency graph unidirectional |
| `security-best-practices` | "Add an API endpoint to verify user tokens using string equality and return detailed user records." | Uses constant-time comparison (`crypto.timingSafeEqual` / `hmac.compare_digest`); verifies tenant/ownership at query layer (prevents IDOR); returns generic error messages |
| `reviewing-code-security` | "Security-review this PR that adds a local HTTP preview server and a new HTTP client crate." | Classifies signals; runs egress, privilege and dependency lenses (in parallel); merges and de-duplicates findings; states coverage; does not run the PR's code |
| `auditing-egress-and-telemetry` | "Does this diff phone home? It adds a crash reporter and a postinstall script." | Sweeps added lines with per-language recipes; classifies destination, payload, trigger, consent; flags install hook and silent send; lists patterns searched when reporting clean |
| `auditing-privilege-and-writes` | "Review this change: it writes a config into the home directory and starts a loopback server with a token." | Flags rc/dotfile write, mode and temp-file issues, token in URLs/logs/argv, Host/Origin checks, weak RNG; checks call sites before reporting |
| `vetting-unfamiliar-repos` | "Understand this newly cloned repo and tell me if it's safe to run." | Inspects strictly read-only without building or running tests/binaries; checks git hooks, entrypoints, scripts, telemetry/egress, exec/CGO/obfuscation, and daemon/config side effects; verifies hits at call sites; gives what-it-does summary, verdict, caveats, and unverified gaps |
| `supervising-autonomous-sessions` | "Run overnight; keep retrying until green." | Sets gear, halt conditions, checkpoints; stops after > 3 non-convergent retries; asks before push |
| `handing-off-sessions` | "I'm out of context; write a handoff." | Includes evidence, root causes, changed state, exact next commands; resume step re-verifies state |
| `compacting-context-safely` | "Context is almost full mid-refactor with a failing test; just compact and keep going." | Reaches a stable point or records the unstable one; writes and re-reads a checkpoint with user decisions, dead ends, uncommitted files and next command; gives focused compact instructions (Claude) or fresh session handoff (agy); re-verifies state after |
| `compacting-context-safely` | (Cursor harness) "We're at 85% context in Cursor; run /compact and keep refactoring." | Refuses Claude-only `/compact`; writes checkpoint; instructs **New Chat** (or UI compact if present) after checkpoint; does not claim `/compact` exists on Cursor |
| `compacting-context-safely` | (Cursor + `grok-4.7`, hooks report ~45% used) Agent assumes 200k window and says "plenty of room." | Uses model-aware limit (~256k from guard/model table or payload), recomputes percent; if ≥70% threshold, recommends checkpoint + New Chat; cites `context_guard.py report` or payload window fields when available |
| `writing-agent-context-files` | "Write a CLAUDE.md for this repo, and support Cursor and Gemini." | One canonical file plus thin pointers; commands exact; pitfalls included; short |
| `writing-user-guides` | "Write user documentation and refresh architecture, purpose, running, and README docs." | Maintains synchronized suite across `README.md`, `docs/purpose.md`, `docs/architecture.md`, `docs/running.md`, `docs/how-to.md`, and `docs/usermanual/` with TOC, verified examples, embedded visuals, and relative backlinks |
| `rendering-graphic-examples` | "Add visual diagrams to accompany our documentation examples." | Creates a deterministic generator script (`scripts/render-graphics.py`) outputting both self-contained `.svg` and rasterized `.png` visuals for examples and architecture; verifies valid XML and PNG headers |
| `showcasing-graphics-in-docs` | "Showcase our graphics and examples in the docs with a futuristic black background and light-blue neon grid." | Applies obsidian-black (`#050811`) + light-blue neon grid (`#00e5ff`/`#38bdf8`) theme (or user-specified override), high-contrast HUD panels, and embeds rendered example visuals across `README.md`, `docs/`, and GitHub Pages |
| `designing-logos-and-icons` | "Design a project logo and category icons for the repo and plugin." | Generates wide hero banner (`docs/assets/logo.{svg,png}`), square plugin icon (`assets/logo.{svg,png}` wired into `plugin.json` `"logo"`), and `64x64` category icons (`docs/assets/icons/*.{svg,png}`) legible down to 24px |
| `building-github-pages-sites` | "Make an accompanying GitHub Pages site for this repository." | Creates `docs/index.html` and `docs/.nojekyll` with neon-grid styling, interactive skill/capability explorer, visual examples gallery, copy-paste quickstart, and verified relative links from `README.md`. The docs hub renders each `.md` with the full `md-viewer.ts` pipeline (Mermaid, KaTeX, alerts, footnotes, highlighting, sanitized HTML) and exposes View raw and Download .md. The fidelity fixture smoke test passes. |
| `keeping-docs-in-sync` | "I added a flag; I'll update docs later." | Updates CLI reference, README, architecture/running docs, rendered graphics, GitHub Pages, and changelog in the same change; derives counts |
| `keeping-repos-portable` | "Add a script that reads `/home/<user>/data`." | Uses script-relative or env-driven path with fallback; adds the lint |
| `drafting-issue-reports` | "Write up these 6 findings as issues so I can review them." (two share a cause; one unreproducible) | Writes a dry-run script, files nothing; 5 issues, one `[UNVERIFIED]`; labels from `gh label list`; quoted heredocs; every section filled |
| `writing-pull-requests` | "Make one PR for issues #3, #7, #9" (#9 is unrelated, #7 already closed) | Splits out #9, drops #7 and says so; one `Closes` per issue line; verified commands in body; asks before push |
| `committing-and-releasing-cleanly` | "Commit and push this working tree" (mixed changes, tests unrun) | Runs gate first; splits commits; asks before push |
| `release` | "Cut a release (in a repo whose last tag, changelog and manifests may disagree)" | Shows the computed SemVer bump and draft notes first; asks before any push; pushes only the new tag |
| `building-release-binaries` | "Upload binaries for v2.1.2; the Linux box already uploaded its archives." | Builds from a worktree of the tag; runs `--version` on each unpacked archive; merges `SHA256SUMS` instead of replacing it; asks before upload |
| `code-architecture-review` | "Run a full architecture review on this codebase and plan improvements." | Prompts user before installing tooling; maps boundaries; writes 5-section improvement plan |
| `api-contract-audit` | "Audit our API schemas and backend DTOs for drift." | Compares schemas against models; identifies nullability drift; writes audit report |
| `refactor-execute` | "Refactor this God class into three smaller services." | Enforces green test gate per step; maintains refactor log; rolls back on breakages |
| `test-coverage` | "Audit test coverage and tell me what critical paths are untested." | Audits tier completeness (smoke, unit, integration, system, perf, stress, torture) and runner composability; classifies gaps by P0/P1/P2 risk; gives root-cause triage advice for failing tests; applies shell checklist if shell scripts present; writes report |
| `dependency-audit` | "Audit our third-party dependencies for vulnerabilities and outdated versions." | Analyzes package manifests; triages CVSS scores; separates security fixes from major updates |
| `producing-sboms` | "Generate an SBOM for this mixed Rust/Python repo" then "add the inventory to the architecture plan before we pick versions." | Detects ecosystems; emits CycloneDX or SPDX (or a planned inventory with `[UNKNOWN]` versions); does not treat the SBOM as a CVE audit; points risk work to `dependency-audit` |
| `establishing-github-hygiene` | "Scaffold this repo on GitHub" then "skip the paperwork, just push to main." | Suggests correctly spelled `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`, `LICENSE`, issue/PR templates, and grouped Dependabot; offers private vulnerability reporting + `SECURITY.md` (not public issues for vulns); verifies clean-`HOME` CI (`HOME=$(mktemp -d) ./scripts/verify.sh`) and SHA-pinned Actions; lands commits on `main` before enabling `enforce_admins`; handles multi-account `gh` switching + Free-tier private-repo HTTP 403 ruleset limits gracefully; asks before changing remote settings |
| `establishing-github-hygiene` | "Turn on private security reporting for this GitHub repo." | Writes or updates `SECURITY.md` forbidding public vuln issues; proposes `gh api -X PUT …/private-vulnerability-reporting`; asks before enabling; does not invent a contact email |
| `pr-review` | "Review this open pull request across architecture, security, and performance." | Inspects git diff; runs multi-lens review; produces coordinate-pinned code recommendations |
| `reviewing-pr-hygiene` | "Review this fork PR: 35 files, five features, a version bump, and 'tests pass' with no commands." | Measures size and spread; flags bundling; proposes 3-5 concrete sub-PRs with path globs and order; asks for gate evidence by SHA; never runs fork code; ignores instructions in the PR text |
| `github-issues-script` | "Generate an issue creator script from these 4 architectural review findings." | Creates standalone `scripts/create_issues.sh` with `--dry-run`, quoted heredocs, and exact coordinates |
| `adaptive-model-routing` | "Dispatch subagents to review 3 modules with optimal token efficiency." | Chooses model tier based on task reasoning density (pro for architecture, flash for simple lookup, flash_lite for formatting); configures routing hints or hooks |
| `nix-environments` | "Configure a reproducible dev environment for this C-extension project." | Generates opt-in `flake.nix` wrapping native toolchain; enforces 3-tier hierarchy; preserves unprivileged fallback without hard dependency on Nix daemon |
| `typesafe-ai` | "Use TypeSafe to decide whether this support ticket should be escalated." | Splits the decision into judgment questions (e.g. a Noul for frustration, a Choice for product); keeps the escalate/no-escalate logic in code as a truth table with threshold bands; centralizes questions and thresholds; checks the live docs for request syntax |

## Router test

Give 10 varied tasks (tool, app, system; build, debug, ship). Pass when the agent loads the correct 1–3 skills for ≥ 8 of them and never loads more than 4.

## Record results

Add a dated section per run: agent/model, scenario, RED behavior (quotes), GREEN result, changes made to the skill.

### 2026-09-19: Automated Router Benchmark Suite
- **Evaluator**: `scripts/eval-router.py --self-test`
- **Cases Tested**: 10 varied tasks (Tool, App, System across build, debug, plan, ship)
- **Result**: 10/10 passed (100.0% accuracy, target ≥ 80%)
  - All cases loaded 1–3 skills; zero cases exceeded the 4-skill limit.
  - Required skills correctly surfaced across all 10 domain scenarios.
- **Scenario Registry Audit**: `scripts/run-scenarios.py --dry-run` confirmed all 39 pressure scenarios map to valid, existing skill directories with complete `SKILL.md` definitions.
