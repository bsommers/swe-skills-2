---
name: token-finops
description: Use when forecasting, budgeting, tracking, and reporting LLM token consumption and dollar costs ($/MTok) across frontier models and autonomous agent workflows.
---

# Token FinOps

## Overview

Token FinOps standardizes token forecasting, budgeting, telemetry, and cost reporting on **Million Tokens (MTok)** and **USD ($)** using **abstract model tiers** (`fast`, `standard`, `frontier`) paired with explicit rate cards — never hardcoded model IDs or stale prices.

---

## 1. Tier & Rate-Card Resolution

Before estimating budgets or running multi-step pipelines, resolve the active tier and its $/MTok rates:

1. **Detect Tier & Harness:** Use `routing-work-across-harnesses` (`${ROUTING_SKILL_DIR}/scripts/detect-harness.py`, or inspect `ANTHROPIC_MODEL`, `GEMINI_MODEL`, `OPENAI_MODEL`, workspace configs, or user prompt). Map roles to tiers (`adaptive-model-routing`): e.g. Architect on `frontier`, Builder on `standard`/`fast`, Validator on `fast`.
2. **Resolve $/MTok Rate Card (priority order):**
   - **User-supplied rate card:** Read project/user rate config (e.g. `finops-rates.json` or rates given by the user).
   - **Live provider lookup:** Check the provider's official pricing page before locking a new budget.
   - **Illustrative placeholders:** Only when no live rate or user card is available, use the unverified tier placeholders in `references/rate-card-examples.md` and mark the budget `ESTIMATE (unverified placeholder rates)`.

---

## 2. Tier Cost Model & Formula

$$\text{Cost (USD)} = \left(\frac{\text{Input Tokens}}{1{,}000{,}000} \times \text{Input Rate}\right) + \left(\frac{\text{Output Tokens}}{1{,}000{,}000} \times \text{Output Rate}\right)$$

| Tier | Relative Cost Band | Typical Workload Role |
|---|---|---|
| `fast` | ~1x baseline | File surveys, lint/test loops, mechanical edits, triage |
| `standard` | ~3–5x | Multi-file implementation, refactoring, specs, debugging |
| `frontier` | ~10–25x | Architecture, security audits, formal review, complex plans |

Live pricing pages (check before committing to a dollar budget):
[Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing) · [Google Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing) · [OpenAI pricing](https://platform.openai.com/docs/pricing) · [xAI pricing](https://docs.x.ai/docs/models)

---

## 3. The 4-Phase Budgeting & Monitoring Lifecycle

```
┌─────────────────────────┐     ┌─────────────────────────┐     ┌─────────────────────────┐
│   Phase 1: Forecast     │ ──> │  Phase 1.5: Recalibrate │ ──> │   Phase 2: Live Monitor │
│ (Pre-run estimate Y0)   │     │ (Post-discovery delta)  │     │ (Running turn-by-turn)  │
└─────────────────────────┘     └─────────────────────────┘     └─────────────────────────┘
```

### Phase 1 — Initial Pre-Run Forecast ($Y_0$)
Before reading large file trees or writing code, estimate:
- **Baseline Overhead:** Harness prompt + tool schemas + project rules (~25,000 tokens / 0.025 MTok).
- **File Read Input:** Estimated files to read ($\text{lines} \times 5 \text{ tokens/line}$).
- **Thinking Budget:** *Trivial* 1k–2k · *Simple* 2k–4k · *Moderate* 4k–8k · *Complex* 8k–15k · *Spike* 15k–30k+ tokens.
- **Output Budget:** Anticipated diff/code lines ($\text{lines} \times 5 \text{ tokens/line}$) + prose.

Output allocated budget in tokens and USD against the resolved tier rate card:
`Allocated budget (Y0): ~52,000 tokens (0.052 MTok | $0.0780 USD @ fast tier rate card)`

### Phase 1.5 — Plan-Informed Recalibration ($Y_1$)
Immediately before the first code edit:
- Replace guessed line counts with discovered counts and sum task estimates from `PLAN.md` / `SPEC.md`.
- Report the delta:
  `[RECALIBRATED BUDGET: Y0 → Y1 (0.052 MTok → 0.068 MTok | $0.0780 → $0.1020 USD, Δ+30%) | basis: 7 files discovered]`

### Phase 2 — Turn-by-Turn Telemetry & Warning Gates
Include a compact status line on every turn:
`[BUDGET STATS: Used: 0.021 MTok ($0.0315) / Alloc: 0.068 MTok ($0.1020) | Context: 18,400 tok | Status: ON-TRACK]`

- **Warning Threshold:** When spend crosses **70% of $Y_1$**, set status to `WARNING`.
- **Warning Action:** Pause execution, write `docs/CHECKPOINT.md`, and run the active harness's shrink action per `compacting-context-safely` and `routing-work-across-harnesses`.

---

## 4. Scoped Forecast Calibration

When running a single stage or slice rather than a full pipeline:
- **Scope the Ledger:** Benchmark only the active slice (e.g. `--level build`), and display both **Active Slice Forecast** and **Full Pipeline Forecast**.
- **Ignore Static Asset Bloat:** Exclude binaries, test fixtures, and generated assets from baseline scans.

---

## 5. Summary & Hand-off Reporting

When completing a task, output a FinOps summary block:

```markdown
### 📊 Token FinOps Execution Summary
- **Tier(s) Used**: `fast` (Builder) + `frontier` (Architect)
- **Rate Card Source**: `finops-rates.json` (or live provider pricing / unverified placeholder)
- **Input Consumption**: 95,617 tokens (0.0956 MTok)
- **Output Generation**: 2,820 tokens (0.0028 MTok)
- **Total Spend**: $0.1336 USD (vs. Stage Forecast: $0.1556 USD, Variance: -14.1%)
- **Budget Health**: ✅ Completed under budget
```
