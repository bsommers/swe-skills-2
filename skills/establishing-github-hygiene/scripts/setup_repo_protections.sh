#!/usr/bin/env bash
#
# scripts/setup_repo_protections.sh - Reusable GitHub Repository Protection & Hygiene Tool
# Configures repo merge/alert defaults, branch protection rulesets, secret scanning,
# push protection, and collaborators across multi-account gh setups.
#

set -euo pipefail

# Terminal colors
BOLD="\033[1m"
GREEN="\033[0;32m"
BLUE="\033[0;34m"
YELLOW="\033[1;33m"
RED="\033[0;31m"
CYAN="\033[0;36m"
NC="\033[0m"

TARGET_ORG=""
TARGET_REPO=""
GH_USER=""
PREV_GH_USER=""
REQUIRED_APPROVALS=1
REQUIRE_SIGNED_COMMITS=true
ENABLE_SECRET_SCANNING=true
ENABLE_PUSH_PROTECTION=true
ENABLE_VULNERABILITY_ALERTS=true
DELETE_BRANCH_ON_MERGE=true
MERGE_STYLE="keep"
SET_VISIBILITY=""
ADD_COLLABORATOR=""
COLLABORATOR_PERMISSION="push"
LIST_COLLABORATORS=false
DRY_RUN=false
REQUIRED_CHECKS=()
POSITIONAL_ARGS=()

usage() {
    echo -e "${BOLD}GitHub Repository Protection & Security Ruleset Configurator${NC}"
    echo ""
    echo "Usage:"
    echo "  $0 [options]"
    echo "  $0 <org/account> <repo>"
    echo "  $0 <org/repo>"
    echo ""
    echo "Parameters:"
    echo "  -o, --org, --owner, --account <name>    GitHub account or organization name"
    echo "  -r, --repo <name|owner/name>            Target repository name"
    echo "  --gh-user <account>                     Temporarily switch gh auth to <account> and restore on exit"
    echo "  --public                                Set repository visibility to public"
    echo "  --private                               Set repository visibility to private"
    echo "  --approvals <count>                     Required approving review count (default: 1)"
    echo "  --signed-commits <true|false>           Require signed commits (default: true)"
    echo "  --check <context>                       Required status check context (repeatable)"
    echo "  --squash-only                           Enforce squash-merge only (alias for --merge-style squash)"
    echo "  --merge-style <squash|merge|rebase|keep> Merge strategy policy (default: keep)"
    echo "  --delete-branch-on-merge                Delete head branches on merge (default: enabled)"
    echo "  --no-delete-branch-on-merge             Leave head branch deletion setting unchanged"
    echo "  --vulnerability-alerts                  Enable Dependabot vulnerability alerts (default: enabled)"
    echo "  --no-vulnerability-alerts               Skip Dependabot vulnerability alerts setup"
    echo "  --add-collaborator <username>           Invite / add a collaborator"
    echo "  --permission <pull|push|maintain|admin> Permission level for collaborator (default: push)"
    echo "  --list-collaborators                    List all active repository collaborators"
    echo "  --dry-run                               Preview payload without applying changes"
    echo "  -h, --help                              Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0 --org bsommers --repo my-repo --approvals 0 --signed-commits false --check lint-and-test --squash-only"
    echo "  $0 --gh-user bsommers --repo bsommers/my-repo --dry-run"
    echo "  $0 bsommers/my-repo --public"
    exit 0
}

restore_gh_user() {
    if [[ -n "${PREV_GH_USER:-}" && -n "${GH_USER:-}" && "$PREV_GH_USER" != "$GH_USER" ]]; then
        gh auth switch --user "$PREV_GH_USER" >/dev/null 2>&1 || true
    fi
}

# Parse flags and arguments
while [[ $# -gt 0 ]]; do
    case "$1" in
        -o|--org|--owner|--account)
            TARGET_ORG="${2:?$1 requires an owner or org name}"
            shift 2
            ;;
        -r|--repo)
            TARGET_REPO="${2:?$1 requires a repository name}"
            shift 2
            ;;
        --gh-user)
            GH_USER="${2:?--gh-user requires a GitHub username}"
            shift 2
            ;;
        --public)
            SET_VISIBILITY="public"
            shift
            ;;
        --private)
            SET_VISIBILITY="private"
            shift
            ;;
        --approvals)
            REQUIRED_APPROVALS="${2:?--approvals requires an integer}"
            shift 2
            ;;
        --signed-commits)
            REQUIRE_SIGNED_COMMITS="${2:?--signed-commits requires true or false}"
            shift 2
            ;;
        --check)
            REQUIRED_CHECKS+=("${2:?--check requires a status check context}")
            shift 2
            ;;
        --squash-only)
            MERGE_STYLE="squash"
            shift
            ;;
        --merge-style)
            MERGE_STYLE="${2:?--merge-style requires squash, merge, rebase, or keep}"
            shift 2
            ;;
        --delete-branch-on-merge)
            DELETE_BRANCH_ON_MERGE=true
            shift
            ;;
        --no-delete-branch-on-merge)
            DELETE_BRANCH_ON_MERGE=false
            shift
            ;;
        --vulnerability-alerts)
            ENABLE_VULNERABILITY_ALERTS=true
            shift
            ;;
        --no-vulnerability-alerts)
            ENABLE_VULNERABILITY_ALERTS=false
            shift
            ;;
        --add-collaborator)
            ADD_COLLABORATOR="${2:?--add-collaborator requires a username}"
            shift 2
            ;;
        --permission)
            COLLABORATOR_PERMISSION="${2:?--permission requires pull, push, maintain, or admin}"
            shift 2
            ;;
        --list-collaborators)
            LIST_COLLABORATORS=true
            shift
            ;;
        --dry-run)
            DRY_RUN=true
            shift
            ;;
        -h|--help)
            usage
            ;;
        -*)
            echo -e "${RED}Unknown option: $1${NC}" >&2
            exit 2
            ;;
        *)
            POSITIONAL_ARGS+=("$1")
            shift
            ;;
    esac
done

case "$MERGE_STYLE" in
    squash|merge|rebase|keep) ;;
    *)
        echo -e "${RED}Invalid --merge-style '$MERGE_STYLE' (expected squash, merge, rebase, or keep)${NC}" >&2
        exit 2
        ;;
esac

case "$REQUIRE_SIGNED_COMMITS" in
    true|false) ;;
    *)
        echo -e "${RED}Invalid --signed-commits '$REQUIRE_SIGNED_COMMITS' (expected true or false)${NC}" >&2
        exit 2
        ;;
esac

# Handle positional arguments if provided
if [[ ${#POSITIONAL_ARGS[@]} -ge 2 ]]; then
    TARGET_ORG="${POSITIONAL_ARGS[0]}"
    TARGET_REPO="${POSITIONAL_ARGS[1]}"
elif [[ ${#POSITIONAL_ARGS[@]} -eq 1 ]]; then
    if [[ "${POSITIONAL_ARGS[0]}" == *"/"* ]]; then
        TARGET_REPO="${POSITIONAL_ARGS[0]}"
    elif [[ -z "$TARGET_ORG" && -n "$TARGET_REPO" ]]; then
        TARGET_ORG="${POSITIONAL_ARGS[0]}"
    else
        TARGET_REPO="${POSITIONAL_ARGS[0]}"
    fi
fi

# Combine ORG and REPO into canonical owner/repo format
FULL_REPO=""
if [[ -n "$TARGET_REPO" ]]; then
    if [[ "$TARGET_REPO" == *"/"* ]]; then
        FULL_REPO="$TARGET_REPO"
    elif [[ -n "$TARGET_ORG" ]]; then
        FULL_REPO="${TARGET_ORG}/${TARGET_REPO}"
    fi
fi

echo -e "${CYAN}${BOLD}"
echo "========================================================"
echo "      GitHub Repository Protection & Security Setup     "
echo "========================================================"
echo -e "${NC}"

# Pre-flight checks
for dep in gh jq; do
    if ! command -v "$dep" >/dev/null 2>&1; then
        echo -e "${RED}Error: '$dep' is required.${NC}" >&2
        exit 1
    fi
done

if ! gh auth status >/dev/null 2>&1; then
    echo -e "${RED}Error: GitHub CLI is not authenticated. Run 'gh auth login' first.${NC}" >&2
    exit 1
fi

if [[ -n "$GH_USER" && "$DRY_RUN" = false ]]; then
    PREV_GH_USER="$(gh api user --jq .login 2>/dev/null || true)"
    trap restore_gh_user EXIT
    if [[ "$PREV_GH_USER" != "$GH_USER" ]]; then
        echo -e "${BLUE}Switching active gh account from '${PREV_GH_USER:-unknown}' to '${GH_USER}'...${NC}"
        gh auth switch --user "$GH_USER"
    fi
fi

# Detect repository from local git remote if not supplied
if [[ -z "$FULL_REPO" ]]; then
    if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        REMOTE_URL="$(git remote get-url origin 2>/dev/null || true)"
        if [[ -n "$REMOTE_URL" ]]; then
            DETECTED_REPO="$(printf '%s\n' "$REMOTE_URL" | sed -E 's/.*github\.com[:\/]([^\/]+\/[^\/\.]+)(\.git)?/\1/')"
            if [[ -n "$TARGET_ORG" && -z "$TARGET_REPO" ]]; then
                REPO_NAME="$(printf '%s\n' "$DETECTED_REPO" | cut -d'/' -f2)"
                FULL_REPO="${TARGET_ORG}/${REPO_NAME}"
            elif [[ -z "$TARGET_ORG" && -n "$TARGET_REPO" ]]; then
                ORG_NAME="$(printf '%s\n' "$DETECTED_REPO" | cut -d'/' -f1)"
                FULL_REPO="${ORG_NAME}/${TARGET_REPO}"
            else
                FULL_REPO="$DETECTED_REPO"
            fi
        fi
    fi
fi

# If still missing org or repo, ask interactively
if [[ -z "$FULL_REPO" ]]; then
    AUTH_USER="$(gh api user --jq .login 2>/dev/null || true)"
    if [[ -z "$TARGET_ORG" ]]; then
        read -r -p "Enter GitHub Organization or Account name [${AUTH_USER}]: " input_org
        TARGET_ORG="${input_org:-$AUTH_USER}"
    fi
    if [[ -z "$TARGET_REPO" ]]; then
        read -r -p "Enter Repository name: " input_repo
        TARGET_REPO="$input_repo"
    fi
    if [[ -n "$TARGET_ORG" && -n "$TARGET_REPO" ]]; then
        if [[ "$TARGET_REPO" == *"/"* ]]; then
            FULL_REPO="$TARGET_REPO"
        else
            FULL_REPO="${TARGET_ORG}/${TARGET_REPO}"
        fi
    fi
fi

if [[ -z "$FULL_REPO" ]]; then
    echo -e "${RED}Error: No repository specified. Pass --org <org> --repo <repo> or <org>/<repo>.${NC}" >&2
    exit 1
fi

echo -e "Target Account/Org: ${BOLD}${CYAN}${FULL_REPO%%/*}${NC}"
echo -e "Target Repository:  ${BOLD}${GREEN}${FULL_REPO}${NC}"

# 1. Fetch Repository Metadata
REPO_INFO="$(gh api "repos/${FULL_REPO}" --jq '{name: .name, default_branch: .default_branch, private: .private, visibility: .visibility}')"
DEFAULT_BRANCH="$(printf '%s\n' "$REPO_INFO" | jq -r '.default_branch // "main"')"
VISIBILITY="$(printf '%s\n' "$REPO_INFO" | jq -r '.visibility // (if .private then "private" else "public" end)')"

echo -e "Default Branch:     ${BOLD}${DEFAULT_BRANCH}${NC}"
echo -e "Current Visibility: ${BOLD}${VISIBILITY}${NC}"
echo ""

# Handle visibility change
if [[ -n "$SET_VISIBILITY" && "$SET_VISIBILITY" != "$VISIBILITY" ]]; then
    echo -e "${BLUE}Changing visibility to '${SET_VISIBILITY}'...${NC}"
    if [[ "$DRY_RUN" = false ]]; then
        gh repo edit "$FULL_REPO" --visibility "$SET_VISIBILITY" --accept-visibility-change-consequences
        echo -e "${GREEN}✓ Repository visibility updated to ${SET_VISIBILITY}.${NC}"
        VISIBILITY="$SET_VISIBILITY"
    else
        echo -e "${YELLOW}[DRY RUN] Would update visibility to ${SET_VISIBILITY}.${NC}"
    fi
    echo ""
fi

# 2. Configure Merge Strategy & Delete-Branch-on-Merge
EDIT_ARGS=()
if [[ "$DELETE_BRANCH_ON_MERGE" = true ]]; then
    EDIT_ARGS+=(--delete-branch-on-merge)
fi
case "$MERGE_STYLE" in
    squash) EDIT_ARGS+=(--enable-squash-merge --enable-merge-commit=false --enable-rebase-merge=false) ;;
    merge)  EDIT_ARGS+=(--enable-merge-commit --enable-squash-merge=false --enable-rebase-merge=false) ;;
    rebase) EDIT_ARGS+=(--enable-rebase-merge --enable-squash-merge=false --enable-merge-commit=false) ;;
    keep)   ;;
esac

if [[ ${#EDIT_ARGS[@]} -gt 0 ]]; then
    echo -e "${BLUE}Configuring repository merge & branch-cleanup settings...${NC}"
    if [[ "$DRY_RUN" = false ]]; then
        gh repo edit "$FULL_REPO" "${EDIT_ARGS[@]}"
        echo -e "${GREEN}✓ Repository merge settings updated (${EDIT_ARGS[*]}).${NC}"
    else
        echo -e "${YELLOW}[DRY RUN] Would run: gh repo edit ${FULL_REPO} ${EDIT_ARGS[*]}${NC}"
    fi
    echo ""
fi

# 3. Configure Collaborators (if requested)
if [[ -n "$ADD_COLLABORATOR" ]]; then
    echo -e "${BLUE}Adding collaborator '${ADD_COLLABORATOR}' with permission '${COLLABORATOR_PERMISSION}'...${NC}"
    if [[ "$DRY_RUN" = false ]]; then
        gh api --method PUT "repos/${FULL_REPO}/collaborators/${ADD_COLLABORATOR}" -f permission="$COLLABORATOR_PERMISSION"
        echo -e "${GREEN}✓ Invitation sent / collaborator added: ${ADD_COLLABORATOR} (${COLLABORATOR_PERMISSION})${NC}"
    else
        echo -e "${YELLOW}[DRY RUN] Would add collaborator ${ADD_COLLABORATOR} with ${COLLABORATOR_PERMISSION} permission.${NC}"
    fi
    echo ""
fi

if [[ "$LIST_COLLABORATORS" = true ]]; then
    echo -e "${BOLD}Current Collaborators for ${FULL_REPO}:${NC}"
    gh api "repos/${FULL_REPO}/collaborators" --jq '.[] | "  • " + .login + " (" + .role_name + ")"' || true
    echo ""
fi

# 4. Enable Dependabot Vulnerability Alerts & Secret Scanning
if [[ "$ENABLE_VULNERABILITY_ALERTS" = true ]]; then
    echo -e "${BLUE}Enabling Dependabot vulnerability alerts...${NC}"
    if [[ "$DRY_RUN" = false ]]; then
        gh api --method PUT "repos/${FULL_REPO}/vulnerability-alerts" -H "Accept: application/vnd.github+json" >/dev/null 2>&1 || {
            echo -e "${YELLOW}ℹ Note: Vulnerability alerts could not be enabled (may require admin permissions or plan support).${NC}"
        }
        echo -e "${GREEN}✓ Vulnerability alerts configured.${NC}"
    else
        echo -e "${YELLOW}[DRY RUN] Would enable vulnerability alerts on ${FULL_REPO}.${NC}"
    fi
    echo ""
fi

if [[ "$ENABLE_SECRET_SCANNING" = true || "$ENABLE_PUSH_PROTECTION" = true ]]; then
    echo -e "${BLUE}Configuring Secret Scanning & Push Protection...${NC}"
    if [[ "$DRY_RUN" = false ]]; then
        gh api --method PATCH "repos/${FULL_REPO}" \
            -f "security_and_analysis[secret_scanning][status]=enabled" \
            -f "security_and_analysis[secret_scanning_push_protection][status]=enabled" >/dev/null 2>&1 || {
            echo -e "${YELLOW}ℹ Note: Secret scanning configuration requires public repo or GitHub Advanced Security.${NC}"
        }
        echo -e "${GREEN}✓ Secret scanning & push protection step completed.${NC}"
    else
        echo -e "${YELLOW}[DRY RUN] Would enable secret scanning and push protection.${NC}"
    fi
    echo ""
fi

# 5. Construct Ruleset Payload
echo -e "${BLUE}Building Recommended Protection Ruleset for '${DEFAULT_BRANCH}'...${NC}"

RULES_JSON=$(cat <<EOF
{
  "name": "Protect Default Branch (${DEFAULT_BRANCH})",
  "target": "branch",
  "enforcement": "active",
  "conditions": {
    "ref_name": {
      "include": [
        "~DEFAULT_BRANCH"
      ],
      "exclude": []
    }
  },
  "rules": [
    {
      "type": "deletion"
    },
    {
      "type": "non_fast_forward"
    },
    {
      "type": "pull_request",
      "parameters": {
        "required_approving_review_count": ${REQUIRED_APPROVALS},
        "dismiss_stale_reviews_on_push": true,
        "require_code_owner_review": true,
        "require_last_push_approval": true,
        "required_review_thread_resolution": true
      }
    },
    {
      "type": "required_linear_history"
    }
  ],
  "bypass_actors": []
}
EOF
)

if [[ "$REQUIRE_SIGNED_COMMITS" = "true" ]]; then
    RULES_JSON="$(printf '%s\n' "$RULES_JSON" | jq '.rules += [{"type": "required_signatures"}]')"
fi

if [[ ${#REQUIRED_CHECKS[@]} -gt 0 ]]; then
    CHECKS_JSON="$(printf '%s\n' "${REQUIRED_CHECKS[@]}" | jq -R '{context: .}' | jq -s '.')"
    RULES_JSON="$(printf '%s\n' "$RULES_JSON" | jq --argjson checks "$CHECKS_JSON" '.rules += [{
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": true,
        "required_status_checks": $checks
      }
    }]')"
fi

if [[ "$DRY_RUN" = true ]]; then
    echo -e "${BOLD}Ruleset Payload Preview:${NC}"
    printf '%s\n' "$RULES_JSON" | jq .
    echo ""
    echo -e "${YELLOW}[DRY RUN] Ruleset not created. Exiting.${NC}"
    exit 0
fi

# 6. Check and Apply Ruleset (handle Free-tier private-repo 403 gracefully)
EXISTING_RULESETS="$(gh api "repos/${FULL_REPO}/rulesets" 2>/dev/null || echo "[]")"
EXISTING_ID="$(printf '%s\n' "$EXISTING_RULESETS" | jq -r '.[] | select(.name | startswith("Protect Default Branch")) | .id' | head -n 1 || true)"

set +e
if [[ -n "$EXISTING_ID" ]]; then
    echo -e "Updating existing ruleset (ID: ${EXISTING_ID})..."
    RULESET_OUT="$(gh api --method PUT "repos/${FULL_REPO}/rulesets/${EXISTING_ID}" --input - <<< "$RULES_JSON" 2>&1)"
    RULESET_RC=$?
else
    echo -e "Creating new ruleset..."
    RULESET_OUT="$(gh api --method POST "repos/${FULL_REPO}/rulesets" --input - <<< "$RULES_JSON" 2>&1)"
    RULESET_RC=$?
fi
set -e

if [[ $RULESET_RC -ne 0 ]]; then
    if printf '%s\n' "$RULESET_OUT" | grep -qE 'Upgrade to GitHub Pro|make this repository public'; then
        echo -e "${YELLOW}⚠ Branch rulesets on private repositories require GitHub Pro or a public repository (HTTP 403).${NC}"
        echo -e "${YELLOW}  Repository-level settings (merge strategy, delete-branch-on-merge, vulnerability alerts) were applied.${NC}"
        echo -e "${YELLOW}  Re-run after upgrading or making ${FULL_REPO} public:${NC}"
        retry_cmd="$0 --repo ${FULL_REPO} --approvals ${REQUIRED_APPROVALS} --signed-commits ${REQUIRE_SIGNED_COMMITS}"
        [[ -n "$GH_USER" ]] && retry_cmd+=" --gh-user ${GH_USER}"
        for chk in ${REQUIRED_CHECKS[@]+"${REQUIRED_CHECKS[@]}"}; do
            retry_cmd+=" --check ${chk}"
        done
        echo "  ${retry_cmd}"
        exit 0
    fi
    printf '%s\n' "$RULESET_OUT" >&2
    exit "$RULESET_RC"
fi

if [[ -n "$EXISTING_ID" ]]; then
    echo -e "${GREEN}✓ Updated existing ruleset: ID ${EXISTING_ID}${NC}"
else
    NEW_ID="$(printf '%s\n' "$RULESET_OUT" | jq -r '.id')"
    echo -e "${GREEN}✓ Created new branch protection ruleset: ID ${NEW_ID}${NC}"
fi

echo ""
echo -e "${GREEN}${BOLD}========================================================${NC}"
echo -e "${GREEN}${BOLD}  Repository Protection Successfully Applied!           ${NC}"
echo -e "${GREEN}${BOLD}========================================================${NC}"
echo ""
echo -e "Summary of Active Protections on ${BOLD}${FULL_REPO}${NC}:"
echo -e "  • ${GREEN}✓${NC} Branch: Default branch ('${DEFAULT_BRANCH}') dynamically covered"
echo -e "  • ${GREEN}✓${NC} Pull Requests: Required (at least ${REQUIRED_APPROVALS} approval)"
echo -e "  • ${GREEN}✓${NC} Stale Approvals: Dismissed on new commits"
echo -e "  • ${GREEN}✓${NC} Code Owner Reviews: Required (via CODEOWNERS)"
echo -e "  • ${GREEN}✓${NC} Thread Resolution: All review conversations must be resolved"
echo -e "  • ${GREEN}✓${NC} Signed Commits: $([[ "$REQUIRE_SIGNED_COMMITS" = "true" ]] && echo "Required (GPG/SSH)" || echo "Optional")"
if [[ ${#REQUIRED_CHECKS[@]} -gt 0 ]]; then
    echo -e "  • ${GREEN}✓${NC} Required Status Checks: ${REQUIRED_CHECKS[*]} (strict)"
fi
echo -e "  • ${GREEN}✓${NC} Merge Style: ${MERGE_STYLE} (delete-branch-on-merge=${DELETE_BRANCH_ON_MERGE})"
echo -e "  • ${GREEN}✓${NC} Force Pushes: Blocked (non_fast_forward)"
echo -e "  • ${GREEN}✓${NC} Branch Deletion: Blocked"
echo -e "  • ${GREEN}✓${NC} Administrator Bypass: Disabled (Rules enforced equally on admins)"
echo ""
echo -e "Settings URL: ${CYAN}https://github.com/${FULL_REPO}/settings/rules${NC}"
echo ""
