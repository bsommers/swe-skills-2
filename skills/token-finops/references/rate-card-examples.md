# Rate Card Examples (Illustrative Placeholders Only)

> **Warning:** Numbers below are **illustrative placeholders only** — not live provider prices. Always supply your own `finops-rates.json` or verify current rates on your provider's pricing page before signing off on a budget.

## 1. User-Supplied Rate Card (`finops-rates.json`)

Store per-tier $/MTok rates in project or user config so forecasts stay decoupled from concrete model IDs:

```json
{
  "currency": "USD",
  "unit": "per_1M_tokens",
  "verified_at": "YYYY-MM-DD",
  "tiers": {
    "fast":     { "input": 0.75, "output": 3.75,  "context_window": 1000000 },
    "standard": { "input": 2.00, "output": 10.00, "context_window": 1000000 },
    "frontier": { "input": 5.00, "output": 25.00, "context_window": 1000000 }
  }
}
```

## 2. Example Tier Table (Illustrative Placeholders)

| Tier | Placeholder Input ($/MTok) | Placeholder Output ($/MTok) | Typical Workload |
|---|---|---|---|
| `fast` | `$0.75` | `$3.75` | Searches, unit tests, lint/build loops, triage |
| `standard` | `$2.00` | `$10.00` | Multi-file implementation, debugging, refactoring |
| `frontier` | `$5.00` | `$25.00` | Architecture, security audits, complex plans |

## 3. Live Provider Pricing Lookup URLs

- Anthropic Claude: <https://platform.claude.com/docs/en/about-claude/pricing>
- Google Gemini API: <https://ai.google.dev/gemini-api/docs/pricing>
- OpenAI API: <https://platform.openai.com/docs/pricing>
- xAI / Grok: <https://docs.x.ai/docs/models>
