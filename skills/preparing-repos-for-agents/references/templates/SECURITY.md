# Threat model

Status: draft; owner review pending. This is not the vulnerability reporting policy.

Use this page to judge how much protection a change needs: strict at the boundaries below, ordinary everywhere else.

## What we protect

1. FILL-IN: data, credentials, money or availability, most important first.

## Who we trust

| Trusted | Not trusted |
|---|---|
| FILL-IN: for example, the person running it | FILL-IN: for example, input files |

## Threats and defenses

| Threat | Defense | Tests |
|---|---|---|
| FILL-IN: what could happen | the code that stops it | the test that shows it, or "none" |

## Accepted risks

- FILL-IN: known gaps we live with, and why.

## Not threats here

Do not add defenses against these: FILL-IN: for example, a malicious local administrator.

## Changes that need extra care

Ask before weakening a defense above. Add a test that fails without the defense when you change: FILL-IN: the files or behavior.
