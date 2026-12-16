#!/usr/bin/env bash
exec "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/skills/establishing-github-hygiene/scripts/setup_repo_protections.sh" "$@"
