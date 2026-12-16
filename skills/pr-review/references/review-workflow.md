# Review workflow details

Moved from the skill body; behavior unchanged.

## Runtime & Tools

Use your active harness's native file, search, and shell tools (`git diff origin/main...HEAD`, `gh pr diff`, or forge CLI); see `routing-work-across-harnesses` for per-harness tool, argument, and subagent conventions.

---

## PR Review Workflow

```mermaid
flowchart TD
    Start(["Start PR Review"]) --> FetchDiff["1. Fetch PR / Branch Diff & Changed Files"]
    FetchDiff --> TriageDiff["2. Triage Blast Radius & Architecture Impact"]
    TriageDiff --> MultiLensAudit["3. Conduct Multi-Lens Audit"]
    
    subgraph MultiLensAudit ["Multi-Lens Code Audit"]
        L1["Correctness & Logic Edge Cases"]
        L2["Architecture & Dependency Boundaries"]
        L3["Breaking Changes & API Contracts"]
        L4["Error Handling & Resource Leaks"]
        L5["Test Coverage & Verification Gaps"]
        L6["Security & Input Sanitization"]
    end

    MultiLensAudit --> DraftReport["4. Format Actionable Review & Line Comments"]
    DraftReport --> OutputChoice{"Output Target"}
    OutputChoice -- Local Report --> SaveDoc["Save to docs/PR_REVIEW.md or chat"]
    OutputChoice -- GitHub CLI --> SubmitGH["Option to submit via 'gh pr review'"]
    SaveDoc --> End(["Review Complete"])
    SubmitGH --> End
```

---


## Step 4: Submitting via GitHub CLI (`gh`)

When the user requests submitting the review directly to GitHub:

```bash
# Submit review with comments
gh pr review <PR_NUMBER> --approve --body "LGTM! Approved with minor suggestions."
# Or request changes:
gh pr review <PR_NUMBER> --request-changes --body "<Review Markdown>"
# Or general comment:
gh pr review <PR_NUMBER> --comment --body "<Review Markdown>"
```

---


Posting to GitHub is a separate, explicit user decision. Never post from a review run unless asked; show the consolidated reply and the validator result instead.
