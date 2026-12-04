# Branch protection and rulesets

Prefer **Repository rulesets** (Settings → Rules → Rulesets) on orgs and newer personal repos. Classic **Branches → Branch protection rules** remains valid.

Replace `OWNER/REPO` and the check name with the real values. Confirm with `gh api repos/OWNER/REPO/actions/workflows` / recent check-run names before requiring a context.

## Classic branch protection (`main`) via API

```bash
# Inspect current protection (404 = none)
gh api "repos/OWNER/REPO/branches/main/protection" 2>/dev/null || echo "no protection"

# Example: PR required, 1 review, one required check, no force-push
gh api -X PUT "repos/OWNER/REPO/branches/main/protection" \
  -H "Accept: application/vnd.github+json" \
  -f required_status_checks='{"strict":true,"contexts":["lint-and-test"]}' \
  -F enforce_admins=true \
  -f required_pull_request_reviews='{"required_approving_review_count":1,"dismiss_stale_reviews":true}' \
  -F restrictions='' \
  -F allow_force_pushes=false \
  -F allow_deletions=false
```

Solo maintainers may set `required_approving_review_count` to `0` while still requiring PRs + checks so automation and history stay reviewable.

## Ruleset sketch (UI or `gh api`)

Target: default branch / `main`.

| Rule | Value |
|---|---|
| Restrict updates | on |
| Require pull request | on |
| Required approvals | 1 (0 if solo) |
| Dismiss stale reviews | on |
| Require status checks | on + named checks |
| Require branch up to date | on when checks exist |
| Block force pushes | on |
| Block deletions | on |

## Repo settings worth flipping

```bash
# Delete head branches on merge; suggest squash if the team wants linear history
gh repo edit OWNER/REPO \
  --delete-branch-on-merge \
  --enable-squash-merge \
  --enable-merge-commit=false \
  --enable-rebase-merge=false

# Vulnerability alerts (Dependabot alerts) when available on the plan
gh api -X PUT "repos/OWNER/REPO/vulnerability-alerts" -H "Accept: application/vnd.github+json"

# Private vulnerability reporting (ask first; see private-security-reporting.md)
gh api -X PUT "repos/OWNER/REPO/private-vulnerability-reporting" \
  -H "Accept: application/vnd.github+json"
```

Dependabot config example (commit as `.github/dependabot.yml`):

```yaml
version: 2
updates:
  - package-ecosystem: github-actions
    directory: /
    schedule:
      interval: weekly
  - package-ecosystem: npm   # or pip, cargo, gomod, maven, …
    directory: /
    schedule:
      interval: weekly
```

## Verify

```bash
gh api "repos/OWNER/REPO/branches/main/protection" --jq '{checks:.required_status_checks,reviews:.required_pull_request_reviews,force:.allow_force_pushes,delete:.allow_deletions}'
gh api "repos/OWNER/REPO" --jq '{default:.default_branch,delete_on_merge:.delete_branch_on_merge,squash:.allow_squash_merge}'
```
