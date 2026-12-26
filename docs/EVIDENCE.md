# Evidence: where each skill came from

Skills were distilled from the standards, specs, audits, changelogs, fix-commit histories, and QA reports of 20 repositories (grouped below by domain). Incidents are generalized in the skills; this file records the source so claims can be re-checked. Repository names are the local project names.

## Source repositories

| Domain | Repos | What they contributed |
|---|---|---|
| Autonomous AI | `seed-brain-gh`, `ai-model-learning`, `eval`, `product-owner`, `agent-manager-fe` | constitution of tenets/standards (spec-first, evidence-before-assertion, complexity budgets, determinism, portability, changelog sync); a self-improving agent loop with guardrails and measured token/timeout failures; a multi-agent audit skill; a grounded PRD pipeline; a driver-pattern terminal manager |
| Cybersecurity | `synth`, `oscal-xdr`, `security-skills` | benchmark corpus with a 51-issue audit and remediation plan, governance (holdouts, canaries, CIs); a pitfalls doc for compliance knowledge graphs; security scan/evaluate/remediate skill design |
| Systems programming | `flowscope` | closed-taint-state engine; forensic false-positive elimination (62 FPs → 5 causes); doc-sync rules; spec-folder workflow |
| Ontologies & semantics | `OntoLogic`, `ontological-firewall`, `morphisms-bfo-ext-domains` | compiler with frontend → ModelIR → emitters; security hardening of emitters; replay playbook; semantic boundary validation |
| Infrastructure | `airflow` | 11-stage pipeline, package shadowing, connection leak, data-dir bug, checkpoint notes |
| Software engineering | `feed-brain-gh`, `uitoolbox`, `gemini-chat-exporter` | context-isolated ingestion pipeline; a plugin-contract UI library with a QA pass that found silent bugs; a browser extension with DOM-cascade scraping and hardening |
| Hardware / media | `floppy-music`, `greener-noise`, `cameo4` | small CLI/GUI tools (line-oriented song DSL, CLI+GUI parity, input validation); desktop/hardware vinyl-cutter studio (cross-pipeline geometry/margin desync, stale texture cache across document switches, missing PNG `pHYs` DPI metadata, reference-program parity audit) |

## Skill → evidence

| Skill | Primary evidence |
|---|---|
| `using-swe-skills`, `right-sizing-process` | tiered standards across repos; contrast between one-file tools (`greener-noise`, `floppy-music`) and multi-repo systems |
| `eng` | no external source; a typed entry point added after a review of a sibling `/swe` router found the same routing table repeated in five places that had drifted apart. It keeps one source of truth (`using-swe-skills`) and lints its shortcut table |
| `getting-started` | recurring post-clone onboarding failures (blind `make`/`install.sh` execution before safety checks, guessing missing setup docs, global toolchain mutation, and broken README quickstarts); pairs read-only preflight with a 5-part Getting Started contract emitted by `writing-user-guides` and `scaffolding-new-projects` |
| `release` | ported from the older standalone `swe-skills` suite's release skill (SemVer bump, changelog, annotated tag, confirm before push) |
| `preparing-full-releases` | recurring full-release preparation campaign across 6 coordinated parallel subagents: codebase/boundary map, full-repo sensitivity & hardcoded-path audit with redacted remediation plan, comprehensive user manual and architecture/rationale docs using `https://github.com/bsommers/diagrams-as-code`, changelog/roadmap/README link refresh, and full test-driver execution with linked `docs/TEST_RESULTS.md` |
| `building-release-binaries` | generalized from a Rust terminal app's per-platform release script: macOS GUI targets that would not link when cross-built, a `SHA256SUMS` overwritten by the second host to upload, and archives built from a dirty working tree instead of the tag |
| `writing-intent-briefs` | `product-owner` (`[UNKNOWN]`/`[DECISION NEEDED]`, zero fabrication, Socratic refine); intent-brief and go-ahead specification standards |
| `planning-with-contracts` | spec-driven development standards (spec-first contracts before implementation); `ai-model-learning` plans (global constraints, measured motivation, TDD tasks); `flowscope` numbered spec folders |
| `designing-exhaustive-test-cases` | user directive (2026-11) and cross-repo QA audits (`uitoolbox`, `synth`, `flowscope`): every planned feature must specify an exhaustive pre-build test matrix across happy, boundary, negative, concurrency, and fault dimensions, written RED-first into `tests/<tier>/` and wired into `scripts/verify.sh` to run after every build |
| `token-finops` | no external source; split out of `sizing-limits-from-measurement` to hold the per-model $/MTok rate table in one place instead of two, after the same table was found duplicated (and drifted from actual provider pricing) in both skills |
| `sizing-limits-from-measurement` | `ai-model-learning` REASONING_AND_TOKENS + GUARDRAILS (12k tokens all reasoning; 131k same failure at ~450 s; server context fixed at 32k) |
| `choosing-tools-and-substrates` | polyglot substrate standards (modern toolchains, Astral `uv` primacy); `synth` stdlib-only tooling contract; `oscal-xdr` stack rationale |
| `designing-layered-pipelines` | `OntoLogic` and `feed-brain-gh` architecture; `airflow` thin DAGs; `agent-manager-fe` duplicate protocol types fixed by re-export; layered architectural tiering |
| `designing-uniform-surfaces` | bilterm `Action`/`apply` dispatch and Phase 49 command-parity checklist (colon, palette, keymap, RPC, MCP); user directive (2026-11) that all surfaces be uniform by default |
| `designing-plugin-contracts` | `agent-manager-fe` ADRs (driver contract, discovery/reattach, mock/live socket); `uitoolbox` ChartPlugin contract |
| `designing-testable-seams` | `ai-model-learning` constructor-injection rule, typed exceptions, best-effort side paths, narrowed except fix |
| `evolving-schemas-and-contracts` | `oscal-xdr` PITFALLS; `ai-model-learning` optional `lesson` field, `TokenUsage` invariant |
| `defending-architecture-decisions` | dual-axis architectural decision defense standard; `agent-manager-fe` ADR format |
| `code-architecture-review` | `feed-brain-gh` AST and graph mapping; `uitoolbox` modular architecture review; Graphify structural knowledge graph workflow |
| `architecture-best-practices` | Hexagonal and clean architecture principles distilled across `feed-brain-gh`, `OntoLogic`, and `agent-manager-fe`; decoupling core domain logic from I/O frameworks, acyclic dependency graphs, and contract-first DTO boundaries |
| `machine-readable-architecture` | multi-repo architecture drift where prose docs and hand-drawn diagrams contradicted live code; canonical C4 `architecture/model.json` validated by `model.schema.json` with a projected `workspace.dsl` and explicit `running` vs `specified` element status |
| `live-ui-feedback` | interactive Vite UI builds where operators wanted to watch reloads locally and leave asynchronous feedback without inventing a hosted comment service; loopback-bound `feedback-plugin.js` appending JSONL to gitignored `web/feedback/inbox.jsonl` |
| `api-contract-audit` | `oscal-xdr` schema drift audit; `agent-manager-fe` DTO / API protocol synchronization; OpenAPI and Protobuf contract checks |
| `refactor-execute` | `flowscope` spec-driven refactor execution; Fowler refactoring catalogs with green-test gating and rollback protection |
| `managing-complexity-budgets` | engineering complexity budget standards (250 LOC per-file budget, dual-gate static analysis) |
| `designing-data-pipelines` | `airflow` fix history (Neo4j connection leak, data-dir env var, `oscal_airflow` rename, diverse top-10) and `oscal-xdr` pitfalls |
| `building-unattended-agent-loops` | `ai-model-learning` guardrails, progress-detection plan (284k-token trial), sandbox constraints |
| `grounding-ai-outputs` | `oscal-xdr` (no LLM in audit path); `product-owner` grounding; `synth` blinded export and canaries |
| `scaffolding-new-projects` | `clif2OntoLogic` bootstrap (upstream repos cloned into ignored `input/`, plan saved in-repo); recurring empty-dir and unrun-quickstart issues |
| `building-small-cli-tools` | `greener-noise` (CLI+GUI parity, validation), `floppy-music` (DSL, `--list`), `OntoLogic` (clean exit codes) |
| `building-installers-and-onboarding` | `climah` (`climah init` post-init workflow gap where users lacked in-tool next-step breadcrumbs and bootstrap guidance); `swe-skills` multi-scope `scripts/install.sh` (user home, global, custom project/prefix targets) |
| `building-code-generators` | `OntoLogic` fixes (topological class sort, OWL well-formedness, Cypher escaping, MERGE parent, per-class Java files); prototypical template isolation standard (isolated template files, zero script-embedded heredocs) |
| `parsing-untrusted-text-robustly` | `gemini-chat-exporter` (selector cascade, nested-list duplication, table pipes); anchor-parser fence immunity; Mermaid label fix; `uitoolbox` date bugs |
| `hardening-trust-boundaries` | `OntoLogic` shell-injection and Cypher-escape fixes; `ai-model-learning` Dockerfile allowlist and "speed bump, not a sandbox"; `synth` sanitizer secondary-injection fixes; extension SECURITY doc |
| `hardening-ci-workflows` | batch of CI/supply-chain hardening PRs: SHA pins verified against tags, least-privilege permissions, env-passed inputs, dependency policy gate, fmt-only-first landing |
| `running-local-ci` | `gha-vm-runners` (`local-ci.sh` workflow mirror & disposable Ubuntu 24.04 KVM self-hosted runners for `cvm`, `OntoLogic`, `flowscope`); standing quota-conservation rule preventing WIP push-and-pray CI loops |
| `using-local-tool-registry` | `~/src` ecosystem (`cvm` 13-backend sandbox & COW branch runner, `win-devvm` unattended Windows 11 KVM/Parallels VM with MSVC, `gha-vm-runners`, `fedora-vms`, `freebsd-kvm`, `flowscope`, `synth`, `eval`, `CLI-Anything`); centralized `scripts/tool-registry.py` scanner and lifecycle recommender |
| `running-agents-in-sandboxes` | running unattended subagents in isolated container/devcontainer/VM sandboxes (Docker, Podman, `devcontainer`, KVM/Apple VZ, and optional `cvm` wrapper); copy-in/copy-out workspace isolation, skip-approval flags strictly inside isolation, spend/network caps, host-side verify before merge |
| `capturing-reusable-tooling` | standing operator rule to persist helpers invented during plan/build, reuse via a configurable remote repo index (`scripts/repo-index.py`, default owner in `docs/repo-index.defaults.json`) plus local `$SWE_SRC_ROOT` siblings, and promote general capabilities out of throwaway chat/`/tmp` paths |
| `bounding-untrusted-resource-use` | image-header dimension DoS (multi-GB allocation from a tiny header); capped histories that broke `len()`-as-cursor consumers |
| `controlling-processes-safely` | stop command signalling a PID from a stale lockfile; PID range validation and flock-based ownership proof with a real bystander-process test |
| `keeping-event-loops-responsive` | wait handler inside a single-owner request loop that deadlocked until timeout; parked-waiter redesign tested over a real socket; key auto-repeat filter placed before the router that swallowed passthrough keys held in a child editor |
| `security-best-practices` | OWASP Top 10 mitigations and secure-by-default architecture distilled from `security-skills`, `synth`, and `ontological-firewall`; constant-time comparisons, strict tenant isolation, memory-hard key derivation, and leak-free error handling |
| `reviewing-code-security` | router distilled from `pr-review` and the security skills; a real external-contributor PR review (loopback preview server, CSP, token handling) exposed the need to pick lenses from diff signals |
| `auditing-egress-and-telemetry` | egress, telemetry and supply-chain checks derived from `dependency-audit` and `hardening-ci-workflows`; validated on an external-contributor PR touching network-adjacent code (`docs/examples/pr169-evaluation.md`) |
| `auditing-privilege-and-writes` | filesystem, process, IPC and token checks derived from `hardening-trust-boundaries` and `security-best-practices`; validated on the same PR (loopback server, CSPRNG duplication, token in replies) |
| `vetting-unfamiliar-repos` | static pre-execution triage workflow distilled from onboarding and vetting an unfamiliar multi-thousand-file Go code-intelligence daemon (catching lazy model downloads, repo-local plugin gates, global agent-config mutations, and daemon socket/cross-repo write trust boundaries without executing repo code) |
| `engineering-for-determinism` | deterministic generation standards (SHA pinning, seeded generators); `synth` regeneration/SHA pins; `airflow` seeded generators and Python-version seed-type bug |
| `nix-environments` | `OntoLogic` and multi-substrate compiler toolchains; hermetic dev shells with `flake.nix` wrapping native toolchains while preserving unprivileged portability via `uv`/`cargo` fallback |
| `layered-verification-gates` | multi-tier verification standards; `airflow` skip behavior; `agent-manager-fe` coverage report; constraint-weakening patterns |
| `driving-browsers-for-qa` | `agent-manager-fe` Playwright QA driver (live tmux/xterm stack, prefixed cleanup, serial session video, fixme steps) |
| `hunting-silent-failures` | `uitoolbox` QA review (four P0 silent bugs) |
| `hunting-cross-pipeline-desync` | `cameo4` desktop/hardware studio audit: UI preview vs. export/wire margin desync (hardcoded defaults), stale GPU image cache on `open A → open B`, exported PNGs missing `pHYs` physical-DPI chunks, and Silhouette Studio behavioral parity (hidden guides excluded, inner-before-outer cut order, keepout zones, keyboard ergonomics) |
| `debugging-across-layers` | `ai-model-learning` hidden context ceiling; `airflow` shadowing and checkpoint with missing data; port-conflict fix |
| `clustering-failures-by-root-cause` | `flowscope` improvement plan 003; `synth` no-degradation ratchets |
| `building-trustworthy-benchmarks` | `synth` audit plan and governance docs; `eval` benchmark-audit prompts and statistical guide |
| `making-verifiable-claims` | `eval` Toulmin claims and statistics guides; verifiable claims standard (evidence before assertion) |
| `test-coverage` | `floppy-music` and `greener-noise` bats test harness; `synth` multi-ecosystem coverage matrix; bats-core/kcov trap debugging and static reachability analysis |
| `dependency-audit` | `synth` and `security-skills` package CVE vulnerability scanning, CVSS scoring triage, and outdated dependency audits |
| `producing-sboms` | release and compliance need for SPDX/CycloneDX inventories; multi-ecosystem generators (Syft, cdxgen, cargo-cyclonedx); split from CVE triage so inventory stays a first-class artifact at spec, examine, and build time |
| `establishing-github-hygiene` | recurring gaps on new and existing GitHub remotes: missing or misspelled `CODE_OF_CONDUCT.md`/`CONTRIBUTING.md`, unprotected `main`, absent Dependabot/secret scanning, missing private vulnerability reporting / `SECURITY.md`, required checks that do not match real CI jobs, offline smoke tests assuming `$HOME` dotfiles or machine-local `TMPDIR`, multi-account `gh` switching leaving the wrong active user, and Free-tier private repos returning HTTP 403 on branch rulesets |
| `curating-github-repos` | maintainer and contributor friction from repository boundary mistakes: monolithic repos bloated by 100+ MB demos/datasets/assets slowing clones and CI, premature splits creating two-PR lockstep churn, `<project>-examples` repos drifting silently without version pinning or CI against core releases, and abandoned repositories left unarchived without successor notices |
| `orchestrating-subagents` | `synth` model-selection guidance; multi-tier subagent verification protocols; `eval` four-agent partitioning; a two-agent incident in this repo where a second agent staged files in a shared checkout and they were swept into the other agent's amend |
| `running-multi-lens-audits` | `eval` benchmark-audit skill; `synth` 51-issue audit |
| `reviewing-repo-health` | user request (2026-11): fan a whole-repo review out to model-matched parallel subagents, run a high-effort code review, check docs and plans for consistency, and plan toward an A+ grade; generalizes `running-multi-lens-audits` to goals, plans and multiple harnesses |
| `auditing-doc-alignment` | same request; this repo's own README, checkpoint and docs carrying different skill counts (68, 69) at once |
| `planning-grade-a-uplift` | same request; the A+ question needs a rubric tied to the project's goals, not a generic checklist |
| `routing-work-across-harnesses` | user request (2026-11) to run the same skills in Claude, agy, pi, opencode and Cursor / Grok Build; Grok Build 2.0.15 CLI, hooks, skills, and slash commands verified empirically on 2026-12-12 |
| `supervising-autonomous-sessions` | bounded autonomous operation rules (variable-gear autonomy, halt-after-3-retries, boundary isolation, evidence rule) |
| `handing-off-sessions` | `airflow` Phase 4.1 checkpoint; `ai-model-learning` full-system rebuild spec; session journaling and incidental tooling standards; `uitoolbox` REBUILD |
| `compacting-context-safely` | `ai-model-learning` measured token failures; `airflow` checkpoint notes; recurring loss of user corrections and repeated dead ends after context compaction |
| `writing-agent-context-files` | `airflow` CLAUDE.md (commands/architecture/pitfalls), `synth` and `flowscope` context files, `.cursorrules`/`AGENTS.md`/`GEMINI.md` in the same repos |
| `writing-user-guides` | `gemini-chat-exporter` and `uitoolbox` user documentation under `docs/`; `scaffolding-new-projects` docs layout; incidents of orphaned documentation subdirectories unreferenced from root READMEs, or missing root READMEs; full documentation suite refresh (`README.md`, `purpose.md`, `architecture.md`, `running.md`, `how-to.md`, `usermanual/`) |
| `rendering-graphic-examples` | `swe-skills` deterministic SVG/PNG diagram pipeline (`scripts/render-graphics.py` + `inkscape` rasterization); incidents where external webfont URLs inside SVGs were stripped by GitHub `camo` or social card previews failed without PNG counterparts |
| `showcasing-graphics-in-docs` | `swe-skills` futuristic obsidian-black + light-blue neon cyber-grid visual showcase across `README.md`, `docs/`, and GitHub Pages; fixing low-contrast dark-on-dark labels and unembedded orphaned assets |
| `designing-logos-and-icons` | `swe-skills` hexagonal cyber-core brand kit (`docs/assets/logo.svg`, square `assets/logo.svg` wired into `plugin.json` `"logo"`, and 6 `64x64` subsystem icons); resolving `agy plugin validate .` missing-logo warnings and 32px icon legibility |
| `building-github-pages-sites` | `swe-skills` accompanying GitHub Pages interactive showcase (`docs/index.html` + `docs/.nojekyll`) with live skill search, category filters, SVG/PNG visual gallery, and verified relative asset links. The full-fidelity Markdown viewer comes from earlier plain `marked` docs hubs that dropped Mermaid, alerts, math and subfolder images. It was verified in headless Chrome on 2026-12-03 against `md-fidelity-fixture.md`. |
| `keeping-docs-in-sync` | living documentation and changelog synchronization standards; `flowscope` doc-sync checklist; `synth` coherence invariant and stale counts |
| `keeping-repos-portable` | repository portability standards (relative pathing, non-root fallbacks); `seed-brain-gh` relative-path fixes; `agent-manager-fe` port fix; `synth` bash 3.2 compatibility |
| `drafting-issue-reports` | `running-multi-lens-audits` issue-file format (51 audit findings filed as problem + proposed fix); user request for a reviewable, unfiled issue script with labels, summary, description, relevance and suggested fix |
| `github-issues-script` | `running-multi-lens-audits` 51-finding issue filing; batch GitHub issue generation with coordinates, impact, and heredoc escaping |
| `writing-pull-requests` | `committing-and-releasing-cleanly` PR-description rule; GitHub closing-keyword docs (one keyword per issue); `gh pr create --help` (2.88: `--dry-run` may still push); ~400-line default from the SmartBear/Cisco code-review study (defect-finding falls off beyond 200–400 lines per review) |
| `pr-review` | `committing-and-releasing-cleanly` review standard; `feed-brain-gh` multi-lens PR review workflow with `gh pr review` |
| `reviewing-pr-hygiene` | PR-size and bundling heuristics from `writing-pull-requests`; external-contributor review practice (bundled five-feature PR, stale base, skipped gate) |
| `committing-and-releasing-cleanly` | commit and release hygiene standards; `flowscope` dual-remote sync; existing release skills |
| `adaptive-model-routing` | multi-tier model router benchmarks and subagent dispatch; token conservation benchmarks across pro, flash, flash_lite tiers |

## Provenance notes

- The engineering standards cited above were distilled into their transferable, substrate-agnostic core: numeric complexity budgets, dual-gate static checks, evidence-before-assertion, and portability lints.
- A few third-party skill libraries were present in the source ecosystem (general process skills). They were used only to avoid duplication; no text was copied.
- Vendor-specific companion pack `typesafe-ai` (vendored from TypeSafe AI's published skill, MIT license preserved at `companions/typesafe-ai/skills/typesafe-ai/LICENSE`) is housed under `companions/` and indexed in `companions.json` rather than the core general skill library.
- Numbers quoted inside skills (e.g. 62 → 5 causes, 51 issues, 284k tokens) come from the source repos' own docs and are examples, not universal thresholds.
