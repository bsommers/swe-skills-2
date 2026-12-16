#!/usr/bin/env bash
exec "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/skills/compacting-context-safely/scripts/chain-session.sh" "$@"
