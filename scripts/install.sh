#!/usr/bin/env bash
# Install swe-skills for Claude Code, Antigravity (agy), opencode, pi, Cursor/Grok Build,
# and the cross-runtime ~/.agents alias. Default is symlinks (edits here propagate); use --copy
# for standalone copies.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SRC="$REPO_ROOT/skills"

usage() {
  cat <<'EOF'
Usage: scripts/install.sh [targets] [options]

Targets (user-level, any combination; default is --all):
  --claude          ${CLAUDE_CONFIG_DIR:-~/.claude}/skills/  (Claude Code; honors CLAUDE_CONFIG_DIR)
  --agy             `agy plugin install` if agy is on PATH, else ~/.gemini/antigravity-cli/skills/
  --cursor          ~/.cursor/skills/            (Cursor / Grok Build Agents Window)
  --grok            ~/.grok/skills/              (Grok Build Terminal UI)
  --opencode        ~/.config/opencode/skills/   (opencode)
  --pi              ~/.pi/agent/skills/          (pi)
  --agents          ~/.agents/skills/            (cross-runtime: Codex, Copilot CLI, Gemini, agy, Grok Build)
  --all             all of the above
  --project DIR     project-level: DIR/.claude/skills, DIR/.agents/skills, DIR/.cursor/skills,
                    DIR/.grok/skills, DIR/.opencode/skills, DIR/.pi/skills, DIR/.cursor/rules/swe-skills.mdc

Options:
  --profile NAME    install subset: core (8 essential), build, review, ship, all (default: all)
  --copy            copy instead of symlink
  --force           replace existing entries with the same name
  --uninstall       remove what this script installed (only entries pointing here / marked)
  --dry-run         print actions, change nothing
  --companion ID    show the pinned install command for a companion pack from companions.json and
                    ask y/N on a terminal before running it; never runs without a typed yes
                    (non-interactive: prints the command only). Installs no swe-skills.
  -h, --help
EOF
}

TARGETS=(); PROJECT=""; MODE=link; FORCE=0; UNINSTALL=0; DRY=0; PROFILE="all"; COMPANION=""
while [ $# -gt 0 ]; do
  case "$1" in
    --claude|--agy|--cursor|--grok|--agents|--opencode|--pi) TARGETS+=("${1#--}") ;;
    --all) TARGETS=(claude agy cursor grok agents opencode pi) ;;
    --project) PROJECT="${2:?--project needs DIR}"; shift ;;
    --profile) PROFILE="${2:?--profile needs name (core, build, review, ship, all)}"; shift ;;
    --copy) MODE=copy ;;
    --force) FORCE=1 ;;
    --uninstall) UNINSTALL=1 ;;
    --dry-run) DRY=1 ;;
    --companion) COMPANION="${2:?--companion needs an id (see companions.json)}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

if [ -n "$COMPANION" ]; then
  command -v python3 >/dev/null 2>&1 || { echo "python3 is required for --companion" >&2; exit 1; }
  if ! info="$(python3 - "$REPO_ROOT/companions.json" "$COMPANION" <<'PY'
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
for c in data.get("companions", []):
    if c["id"] == sys.argv[2]:
        kind = "local" if "path" in c else "remote"
        print(kind)
        print(c.get("path", c.get("install", "")))
        print(c["install"])
        print(c["summary"])
        sys.exit(0)
sys.exit(1)
PY
)"; then
    echo "unknown companion: $COMPANION (see companions.json)" >&2; exit 2
  fi
  kind="$(printf '%s\n' "$info" | sed -n 1p)"
  loc="$(printf '%s\n' "$info" | sed -n 2p)"
  cmd="$(printf '%s\n' "$info" | sed -n 3p)"
  summary="$(printf '%s\n' "$info" | sed -n 4p)"
  echo "Companion pack '$COMPANION' (not part of core swe-skills): $summary"
  if [ "$kind" = "local" ]; then
    echo "Bundled local pack path: $loc"
    echo "Install command: $cmd"
  else
    echo "Install command (pinned tag, public HTTPS):"
    echo "  $cmd"
  fi
  if [ "$DRY" = 1 ] || [ ! -t 0 ] || [ ! -t 1 ]; then
    echo "Not running it (dry run or non-interactive). Run the command yourself if you want the pack."
    exit 0
  fi
  printf 'Run it now? [y/N] '; read -r ans
  case "$ans" in
    y|Y|yes|YES)
      if [ "$kind" = "local" ]; then
        src_pack="$REPO_ROOT/$loc"
        skill_name="$(basename "$src_pack")"
        [ ${#TARGETS[@]} -eq 0 ] && TARGETS=(claude cursor grok agents opencode pi)
        for t in "${TARGETS[@]}"; do
          case "$t" in
            claude) dest="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills" ;;
            cursor) dest="$HOME/.cursor/skills" ;;
            grok) dest="$HOME/.grok/skills" ;;
            agents) dest="$HOME/.agents/skills" ;;
            opencode) dest="${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills" ;;
            pi) dest="$HOME/.pi/agent/skills" ;;
            agy) dest="$HOME/.gemini/antigravity-cli/skills" ;;
            *) continue ;;
          esac
          mkdir -p "$dest"
          rm -rf "$dest/$skill_name"
          ln -s "$src_pack" "$dest/$skill_name"
          echo "installed companion $skill_name -> $dest/$skill_name"
        done
      else
        bash -c "$cmd"
      fi ;;
    *) echo "skipped" ;;
  esac
  exit 0
fi
[ ${#TARGETS[@]} -eq 0 ] && [ -z "$PROJECT" ] && TARGETS=(claude agy cursor grok agents opencode pi)

run() { if [ "$DRY" = 1 ]; then echo "DRY: $*"; else "$@"; fi; }
MARK=".swe-skills-2"   # marker file inside copied skill dirs

is_in_profile() {
  local name="$1"
  case "$PROFILE" in
    all) return 0 ;;
    core)
      case "$name" in
        using-swe-skills|getting-started|planning-with-contracts|designing-exhaustive-test-cases|using-local-tool-registry|capturing-reusable-tooling|running-local-ci|compacting-context-safely|layered-verification-gates|committing-and-releasing-cleanly|orchestrating-subagents|running-agents-in-sandboxes|token-finops|adaptive-model-routing) return 0 ;;
        *) return 1 ;;
      esac ;;
    build)
      case "$name" in
        using-swe-skills|getting-started|planning-with-contracts|designing-exhaustive-test-cases|using-local-tool-registry|capturing-reusable-tooling|running-local-ci|compacting-context-safely|layered-verification-gates|committing-and-releasing-cleanly|orchestrating-subagents|running-agents-in-sandboxes|token-finops|adaptive-model-routing|\
        building-small-cli-tools|building-code-generators|building-installers-and-onboarding|designing-plugin-contracts|designing-testable-seams|designing-uniform-surfaces|engineering-for-determinism|scaffolding-new-projects|preparing-repos-for-agents|establishing-github-hygiene|curating-github-repos|debugging-across-layers|architecture-best-practices|machine-readable-architecture|live-ui-feedback|driving-browsers-for-qa|sweeping-web-uis|checking-web-builds|building-software-forges|abstracting-lessons-from-sessions) return 0 ;;
        *) return 1 ;;
      esac ;;
    review)
      case "$name" in
        using-swe-skills|planning-with-contracts|designing-exhaustive-test-cases|using-local-tool-registry|running-local-ci|compacting-context-safely|layered-verification-gates|committing-and-releasing-cleanly|orchestrating-subagents|token-finops|adaptive-model-routing|\
        pr-review|reviewing-pr-hygiene|reviewing-code-security|auditing-egress-and-telemetry|auditing-privilege-and-writes|vetting-unfamiliar-repos|driving-browsers-for-qa|sweeping-web-uis|checking-web-builds|code-architecture-review|dependency-audit|api-contract-audit|test-coverage|running-multi-lens-audits|hunting-silent-failures|security-best-practices|reviewing-repo-health|auditing-doc-alignment|planning-grade-a-uplift|routing-work-across-harnesses|establishing-github-hygiene|\
        running-review-and-qa-swarms|coordinating-agent-swarms|introspecting-live-agent-sessions|writing-adversarial-qa-tests|gating-performance-regressions) return 0 ;;
        *) return 1 ;;
      esac ;;
    ship)
      case "$name" in
        using-swe-skills|planning-with-contracts|using-local-tool-registry|running-local-ci|compacting-context-safely|layered-verification-gates|committing-and-releasing-cleanly|orchestrating-subagents|token-finops|adaptive-model-routing|\
        release|preparing-full-releases|building-release-binaries|producing-sboms|writing-pull-requests|keeping-docs-in-sync|writing-user-guides|curating-github-repos|rendering-graphic-examples|showcasing-graphics-in-docs|designing-logos-and-icons|building-github-pages-sites|github-issues-script) return 0 ;;
        *) return 1 ;;
      esac ;;
    *) echo "unknown profile: $PROFILE (expected core, build, review, ship, all)" >&2; exit 2 ;;
  esac
}

install_into() {  # $1 = destination skills dir
  local dest="$1" name target
  run mkdir -p "$dest"
  for skill in "$SRC"/*/; do
    name="$(basename "$skill")"; target="$dest/$name"
    if [ "$UNINSTALL" = 0 ] && ! is_in_profile "$name"; then
      continue
    fi
    name="$(basename "$skill")"; target="$dest/$name"
    if [ "$UNINSTALL" = 1 ]; then
      if [ -L "$target" ] && [ "$(readlink "$target")" = "${skill%/}" ]; then run rm "$target"; echo "removed $target"
      elif [ -d "$target" ] && [ -f "$target/$MARK" ]; then run rm -rf "$target"; echo "removed $target"
      fi
      continue
    fi
    if [ -e "$target" ] || [ -L "$target" ]; then
      if [ "$FORCE" = 1 ]; then run rm -rf "$target"
      elif [ -L "$target" ] && [ "$(readlink "$target")" = "${skill%/}" ]; then continue
      else echo "skip (exists, use --force): $target" >&2; continue
      fi
    fi
    if [ "$MODE" = copy ]; then run cp -R "${skill%/}" "$target"; [ "$DRY" = 1 ] || : > "$target/$MARK"
    else run ln -s "${skill%/}" "$target"; fi
  done
  echo "$([ "$UNINSTALL" = 1 ] && echo uninstalled || echo installed) → $dest"
}

for t in "${TARGETS[@]:-}"; do
  case "$t" in
    claude) install_into "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills" ;;
    cursor) install_into "$HOME/.cursor/skills" ;;
    grok) install_into "$HOME/.grok/skills" ;;
    agents) install_into "$HOME/.agents/skills" ;;
    opencode) install_into "${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills" ;;
    pi) install_into "$HOME/.pi/agent/skills" ;;
    agy)
      if command -v agy >/dev/null 2>&1 && [ "$UNINSTALL" = 0 ]; then
        run agy plugin install "$REPO_ROOT"
      elif command -v agy >/dev/null 2>&1; then
        run agy plugin uninstall swe-skills || true
      else
        echo "agy not found; using ~/.gemini/antigravity-cli/skills (the agy CLI does not read ~/.agents/skills)" >&2
        install_into "$HOME/.gemini/antigravity-cli/skills"
      fi ;;
  esac
done

if [ -n "$PROJECT" ]; then
  [ -d "$PROJECT" ] || { echo "no such directory: $PROJECT" >&2; exit 1; }
  PROJECT="$(cd "$PROJECT" && pwd)"
  for d in .claude/skills .agents/skills .cursor/skills .grok/skills .opencode/skills .pi/skills; do install_into "$PROJECT/$d"; done
  rule="$PROJECT/.cursor/rules/swe-skills.mdc"
  if [ "$UNINSTALL" = 1 ]; then run rm -f "$rule"
  else run mkdir -p "$PROJECT/.cursor/rules"; run cp "$REPO_ROOT/templates/cursor/swe-skills.mdc" "$rule"; fi
fi
