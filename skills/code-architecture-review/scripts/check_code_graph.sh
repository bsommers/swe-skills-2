#!/usr/bin/env bash
set -euo pipefail

# check_code_graph.sh - Optional code-graph / AST indexer detector

echo "=== Checking Optional Code-Graph / AST Tooling ==="

found=()
for tool in codegraph graphify scip ctags tree-sitter rg; do
  if command -v "$tool" >/dev/null 2>&1; then
    echo "✓ Found '$tool' on PATH: $(command -v "$tool")"
    found+=("$tool")
  fi
done

if [ ${#found[@]} -eq 0 ]; then
  echo "No optional code-graph CLI found; use native file tools and grep/ripgrep."
  exit 1
fi

exit 0
