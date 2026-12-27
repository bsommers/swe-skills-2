#!/usr/bin/env bash
# Outer driver for standing-order loops: run a harness headless until the ledger has no unblocked work.
set -euo pipefail

LOOPCTL="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/loopctl.py"
MAX_SLEEP=900
STALL_LIMIT=3

usage() {
  cat <<'USAGE'
Usage: loop-drive.sh --claude|--codex|--grok|--cursor|--agy [--continue]
                     [--max-iterations N] [--as NAME] [--dry-run] [-- EXTRA_HARNESS_ARGS...]

--continue  resume the harness's last session instead of starting a new one each run.
No permission-bypass flag is ever added; pass harness flags after --.

Exit: 0 done, 2 usage, 3 blocked on the owner, 4 stalled, 5 grant not active, 6 iteration limit.
USAGE
}

die() { echo "loop-drive: $*" >&2; exit 2; }

harness="" cont=0 max=20 name="" dry=0
extra=()
while [ $# -gt 0 ]; do
  case "$1" in
    --claude|--codex|--grok|--cursor|--agy) [ -z "$harness" ] || die "choose one harness"; harness="${1#--}" ;;
    --continue) cont=1 ;;
    --max-iterations) [ $# -ge 2 ] || die "--max-iterations needs a number"; max="$2"; shift ;;
    --as) [ $# -ge 2 ] || die "--as needs a name"; name="$2"; shift ;;
    --dry-run) dry=1 ;;
    -h|--help) usage; exit 0 ;;
    --) shift; extra=(${@+"$@"}); break ;;
    *) die "unknown argument: $1" ;;
  esac
  shift
done
[ -n "$harness" ] || { usage >&2; exit 2; }
[[ "$max" =~ ^[0-9]+$ ]] || die "--max-iterations needs a number"
[ -z "$name" ] || export SWE_SKILLS_LOOP_NAME="$name"

build_cmd() {  # $1 = prompt; sets cmd
  local resume=()
  case "$harness" in
    claude) if [ "$cont" = 1 ]; then resume=(-c); fi; cmd=(claude ${resume[@]+"${resume[@]}"} -p "$1" ${extra[@]+"${extra[@]}"}) ;;
    codex)
      if [ "$cont" = 1 ]; then cmd=(codex exec resume --last ${extra[@]+"${extra[@]}"} "$1")
      else cmd=(codex exec ${extra[@]+"${extra[@]}"} "$1"); fi ;;
    grok) if [ "$cont" = 1 ]; then resume=(-c); fi; cmd=(grok ${resume[@]+"${resume[@]}"} -p "$1" ${extra[@]+"${extra[@]}"}) ;;
    cursor) if [ "$cont" = 1 ]; then resume=(--continue); fi
      cmd=("${CURSOR_AGENT_BIN:-cursor-agent}" ${resume[@]+"${resume[@]}"} -p "$1" ${extra[@]+"${extra[@]}"}) ;;
    agy) if [ "$cont" = 1 ]; then resume=(--continue); fi; cmd=(agy ${resume[@]+"${resume[@]}"} -p "$1" ${extra[@]+"${extra[@]}"}) ;;
  esac
}

read_status() {  # sets work grant marker wake
  local json
  json="$(python3 "$LOOPCTL" status --json)"
  read -r work grant marker wake < <(printf '%s' "$json" | python3 -c '
import json, sys
s = json.load(sys.stdin)
print(s["work"], s["grant"], s["marker"], s["wake_in_seconds"] if s["wake_in_seconds"] is not None else "-")')
}

if [ "$dry" = 0 ]; then python3 "$LOOPCTL" join >/dev/null; fi  # the stop hook keeps only members going
runs=0 same=0 last=""
while true; do
  read_status
  case "$work" in
    done|idle) echo "loop-drive: nothing left ($work)"; exit 0 ;;
    blocked) python3 "$LOOPCTL" status --md; exit 3 ;;
  esac
  [ "$grant" = active ] || { echo "loop-drive: grant is $grant"; exit 5; }

  prompt=""
  if [ "$work" = work ]; then
    prompt="$(python3 "$LOOPCTL" next --prompt)" || prompt=""  # empty: claimed by other agents
  fi
  if [ -z "$prompt" ]; then
    seconds=60
    if [ "$wake" != - ]; then seconds="$wake"; fi
    if [ "$seconds" -gt "$MAX_SLEEP" ]; then seconds="$MAX_SLEEP"; fi
    if [ "$dry" = 1 ]; then echo "DRY: would sleep ${seconds}s ($work)"; exit 0; fi
    echo "loop-drive: waiting ${seconds}s"
    sleep "$seconds"
    continue
  fi

  build_cmd "$prompt"
  if [ "$dry" = 1 ]; then printf 'DRY:'; printf ' %q' "${cmd[@]}"; echo; exit 0; fi
  [ "$runs" -lt "$max" ] || { echo "loop-drive: reached $max iterations"; exit 6; }
  runs=$((runs + 1))
  "${cmd[@]}" </dev/null || echo "loop-drive: $harness exited $?" >&2

  read_status
  if [ "$marker" = "$last" ]; then same=$((same + 1)); else same=1; last="$marker"; fi
  if [ "$same" -ge "$STALL_LIMIT" ] && [ "$work" = work ]; then
    echo "loop-drive: no progress in $STALL_LIMIT runs"; exit 4
  fi
done
