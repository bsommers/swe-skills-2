# Practice with two independent producers

An operator watches queue depth and response latency. The queue can stay at zero for a minute. A delay of that length would invalidate the latency reading. A fresh page heartbeat says nothing about either measurement.

## Adapt the fixture

Run the following from the skill directory. The helper has no network access or third-party dependencies.

```sh
python3 scripts/dashboard.py fixture > replay.json
python3 scripts/dashboard.py check replay.json
python3 scripts/dashboard.py check --require-complete replay.json
```

The last command prints coverage and exits 1 because the sequence includes deliberate outages. By default a valid sequence exits 0. Invalid input or arguments exit 2. Use `-` in place of the path for standard input. The helper accepts one UTF-8 JSON object up to 1 MiB and rejects duplicate keys and unexpected fields.

Treat this as an adapter format for full snapshots. Keep production APIs intact. Convert incremental streams into snapshots with the product's own deletion and ordering rules first. Use synthetic IDs and values. Do not export real sessions or credentials.

| Field | Meaning |
| --- | --- |
| `version` | Integer 1 |
| `ttl` | Expected roster of 1–256 source labels mapped to positive lifetimes in seconds. Labels begin with a lowercase ASCII letter and may contain lowercase letters, digits, underscores or hyphens, up to 32 characters. |
| `frames` | 1–4096 full snapshots in observation order |
| `now` | Nondecreasing observer clock for a frame, in seconds |
| `samples` | Map of reported roster labels to one sample each |
| `at`, `revision`, `value` | Producer time in seconds, per-source revision and one finite number or null |

Clocks, lifetimes and revisions are nonnegative safe integers. Times share an origin. This replay rejects future samples, regressing clocks, conflicting repeats and older revisions. A repeated identical sample keeps its original age. Each series has its own unit. Coverage counts the series and never adds their values.

| Time | Expected result |
| --- | --- |
| 100 | Both measurements available. Queue depth is zero. |
| 160 | Queue remains current at the inclusive boundary. Latency is unknown. |
| 161 | Queue expires. Latency recovers. |
| 162 | Queue disappears from the snapshot. Count one missing producer. |
| 163 | Both producers have current readings again. |

The four mutually exclusive counts `measured`, `unknown`, `stale` and `missing` sum to `expected`. Stale takes precedence over a null value. If deriving percentages, label the denominator and any missing population. For example, one recorded price among three workloads describes only the priced subtotal.

## Connect the replay to browser QA

1. Inject a fake clock before the first render. Map the relative seconds to a fixed epoch. Intercept each producer independently, then wait for the expected revision or age state. Advance time without delivering a new response at least once.
2. Compare the rendered values and accessible labels to the table. Swap a complete response for a timeout, a malformed response and an HTTP failure in separate runs. Check recovery without a reload.
3. Pan away from live history, switch views, resize, then return. Confirm filters, focus and the selected time window survive. Check layout at a narrow viewport and verify direct navigation to a filtered view.
4. Deliver a late response after recovery. Verify the app discards it. The helper rejects such a replay as invalid input, so inject the response separately in the browser. Also try a label containing harmless HTML markup and verify it remains literal text.
5. For multiple representations of one entity, follow the identity and alias exercise in `driving-browsers-for-qa`. Record the smallest failing synthetic sequence, clock and visible discrepancy.

A sample's age cannot reveal ingestion lag versus clock skew by itself. Capture producer, receipt and display times separately when investigating delays.
