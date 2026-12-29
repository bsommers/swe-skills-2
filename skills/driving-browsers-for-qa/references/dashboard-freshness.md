# Test dashboard identity and freshness

Use browser request interception to replay sanitized responses in a single tab.
Keep the page mounted across updates so stale rows and cached counts can surface.
Set the browser clock before navigation. Give each producer its own sample time
and revision. Record the dashboard's expiry rule, alias map and full snapshot
versus incremental update semantics before choosing expected results.

## Replay sequence

For this example, samples expire when age exceeds 60 seconds. Adapt the boundary
to the product contract. Wait for the expected revision to render after each poll.

| Step | Input | Expected result |
|---|---|---|
| Join | Inventory identifies host H1 by ID. The worker feed uses a declared alias for H1. H2 has a similar display name. One active task belongs to H1. | One task on H1, none on H2. Unknown aliases stay unresolved. Match canonical IDs rather than label substrings. |
| Age | Keep worker samples at time T. Refresh inventory and the page heartbeat at T+60 and T+61. Return HTTP 200 each time. | At 60 seconds the worker is current. At 61 it is stale and excluded from live counts. Inventory remains current. A successful poll cannot renew an old sample. |
| Recover | Send a fresh complete worker snapshot with the task absent, then replay an older revision. | The task disappears from active views and stays absent. Historical bars may remain clearly marked. For incremental feeds, send the specified removal event. |
| Move | Reassign the task to H2 in a newer revision. Give H1 a null CPU reading and H2 a measured zero. | Only H2 owns the active task. H1 shows unknown, H2 shows zero. Exclude missing readings from numeric averages and show unknown when all are missing. |

Repeat with the feeds reversed and with an invalid timestamp. Check the
documented clock-skew policy by moving browser time independently of producer
timestamps. Capture sample time, receipt time and browser time separately.

## Compare every view

For each revision, derive expected active task IDs per host from the fixture.
Compare the Gantt's active bars, host cards and status totals against those
sets, including duplicate counts. Check labels and accessible state as well as
color. Attach the smallest failing response sequence, clock settings and
screenshots to the report.
