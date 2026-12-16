# Branch protection, rulesets, and `setup_repo_protections.sh`

Prefer **Repository rulesets** (Settings -> Rules -> Rulesets) on orgs and newer personal repos. Classic **Branches -> Branch protection rules** remains valid.

Confirm real check-run names (`gh api repos/OWNER/REPO/actions/workflows`) before requiring a status check context, and always run clean-env local CI first:

```bash
tmp_home="$(mktemp -d)" && HOME="$tmp_home" ./scripts/verify.sh && rm -rf "$tmp_home"  # or the project's verify command
```

## Reusable script (`${SKILL_DIR}/scripts/setup_repo_protections.sh`)

If the script is unavailable, run the manual `gh api` / `gh repo edit` commands below directly. Run `--dry-run` first to inspect the ruleset JSON and repo edits without modifying GitHub:

```bash
# Preview for a solo repo with CI check 'lint-and-test', squash-only merges, and auto-restored gh user
${SKILL_DIR}/scripts/setup_repo_protections.sh \
  --gh-user OWNER \
  --repo OWNER/REPO \
  --approvals 0 \
  --signed-commits false \
  --check lint-and-test \
  --squash-only \
  --dry-run

# Apply (push initial hygiene + CI commits to main BEFORE enabling enforce_admins/PR-only rules)
${SKILL_DIR}/scripts/setup_repo_protections.sh \
  --gh-user OWNER \
  --repo OWNER/REPO \
  --approvals 0 \
  --signed-commits false \
  --check lint-and-test \
  --squash-only
```

What the script configures in safe order:
1. If `--gh-user` is given, records the current `gh` account, switches via `gh auth switch --user`, and restores the original account in an `EXIT` trap (even on failure).
2. Applies `gh repo edit` (`--delete-branch-on-merge` and optional `--squash-only` / `--merge-style`).
3. Enables Dependabot vulnerability alerts (`PUT /vulnerability-alerts`) and attempts secret scanning + push protection (`PATCH` repo `security_and_analysis`).
4. Creates or updates the default-branch ruleset (blocks deletion & force-pushes, requires PR + code owner review + thread resolution + linear history + optional signed commits & `--check` contexts).
5. On private GitHub Free repos where `/rulesets` returns HTTP 403 (`Upgrade to GitHub Pro or make this repository public`), prints the applied repo settings + exact retry command and exits `0` without swallowing non-403 errors.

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

## Repo settings & Dependabot config

```bash
# Delete head branches on merge; enforce squash-only linear history
gh repo edit OWNER/REPO \
  --delete-branch-on-merge \
  --enable-squash-merge \
  --enable-merge-commit=false \
  --enable-rebase-merge=false

# Vulnerability alerts (Dependabot alerts)
gh api -X PUT "repos/OWNER/REPO/vulnerability-alerts" -H "Accept: application/vnd.github+json"

# Private vulnerability reporting (ask first; see private-security-reporting.md)
gh api -X PUT "repos/OWNER/REPO/private-vulnerability-reporting" \
  -H "Accept: application/vnd.github+json"
```

Grouped Dependabot config (commit as `.github/dependabot.yml`):

```yaml
version: 2
updates:
  - package-ecosystem: github-actions
    directory: /
    schedule:
      interval: weekly
    groups:
      actions:
        patterns:
          - "*"
  - package-ecosystem: npm   # or pip, cargo, gomod, maven, ...
    directory: /
    schedule:
      interval: weekly
    groups:
      dependencies:
        patterns:
          - "*"
```

## Multi-account `gh` wrapper pattern

```bash
bash -c '
  PREV="$(gh api user --jq .login 2>/dev/null || true)"
  trap '\''[[ -n "${PREV:-}" ]] && gh auth switch --user "$PREV" >/dev/null 2>&1 || true'\'' EXIT
  gh auth switch --user TARGET_OWNER
  # ... gh repo edit / gh api / git push ...
'
```

## Verify

```bash
gh api "repos/OWNER/REPO/branches/main/protection" --jq '{checks:.required_status_checks,reviews:.required_pull_request_reviews,force:.allow_force_pushes,delete:.allow_deletions}'
gh api "repos/OWNER/REPO" --jq '{default:.default_branch,delete_on_merge:.delete_branch_on_merge,squash:.allow_squash_merge}'
```
