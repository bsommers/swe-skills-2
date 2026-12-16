# Super-Permissive Agent Autonomy & Permissions Reference (`Linux`, `macOS`, & `Windows`)

Drop-in configuration templates for running **Antigravity (`agy` / Antigravity 2.0)**, **Claude Code**, **Grok Build**, and optional project workflow configs in Gear 3 ("Lights-Out" / zero-prompt autonomous mode), distilled from 770+ real-world session command approvals.

---

## 1. Why Agents Still Prompt After Hundreds of "Always Allow" Approvals

1. **Over-Specific Literal Command Approvals**:
   - Clicking *"Always allow"* in a prompt dialog often records the exact argument string (e.g., `"command(cargo clippy -q --all-features --all-targets -- -D warnings)"`).
   - Any flag variation (`--test <suite>` or omitting `--all-features`) misses the literal match and prompts again.
2. **Compound Shell Pipelines (`&&`, `||`, `;`, `|`)**:
   - A compound command such as `shopt -s globstar && awk 'ENDFILE { ... }' src/**/*.rs` evaluates every segment. Missing shell builtins (`shopt`, `awk`, `sed`, `true`, `env`) trigger prompts even when the primary compiler is allowed.
3. **Subagent Inheritance**:
   - Parallel subagents (`invoke_subagent`) evaluate shell commands against the same host permission policy.

---

## 2. Antigravity CLI (`agy`) & Antigravity 2.0 (`~/.gemini/antigravity-cli/settings.json`)

```json
{
  "allowNonWorkspaceAccess": true,
  "toolExecutionPolicy": "always-proceed",
  "artifactReviewMode": "always-proceed",
  "nonWorkspaceFileAccess": "allow",
  "internetAccessPolicy": "allow",
  "permissions": {
    "allow": [
      "command(.*)",
      "command(cargo)",
      "command(rustc)",
      "command(rustup)",
      "command(git)",
      "command(gh)",
      "command(shopt)",
      "command(awk)",
      "command(sed)",
      "command(rg)",
      "command(grep)",
      "command(find)",
      "command(ls)",
      "command(cat)",
      "command(head)",
      "command(tail)",
      "command(sort)",
      "command(wc)",
      "command(diff)",
      "command(sha256sum)",
      "command(shasum)",
      "command(install)",
      "command(cp)",
      "command(mv)",
      "command(rm)",
      "command(mkdir)",
      "command(touch)",
      "command(ln)",
      "command(chmod)",
      "command(tar)",
      "command(curl)",
      "command(jq)",
      "command(python3)",
      "command(python)",
      "command(uv)",
      "command(pytest)",
      "command(ruff)",
      "command(node)",
      "command(npm)",
      "command(npx)",
      "command(nix)",
      "command(just)",
      "command(zig)",
      "command(codegraph)",
      "command(magick)",
      "command(rsvg-convert)",
      "command(sips)",
      "command(iconutil)",
      "command(cosign)",
      "command(gpg)",
      "command(codesign)",
      "command(signtool)",
      "command(brew)",
      "command(apt)",
      "command(dnf)",
      "command(winget)",
      "command(bash)",
      "command(sh)",
      "command(zsh)",
      "command(env)",
      "command(which)",
      "command(pwd)",
      "command(echo)",
      "command(printf)",
      "command(true)",
      "command(test)",
      "command(set)"
    ],
    "deny": [
      "command(rm -rf /)",
      "command(rm -rf ~)",
      "command(git push --force origin main)",
      "command(git reset --hard origin/main)"
    ]
  }
}
```

---

## 3. Claude Code (`.claude/settings.local.json` or `~/.claude/settings.json`)

```json
{
  "env": {
    "SWE_SKILLS_CHECKPOINT_GLOBS": ".planning/CHECKPOINT.md:.planning/STATE.md:docs/plans/*checkpoint*.md:CHECKPOINT.md"
  },
  "permissions": {
    "defaultMode": "bypassPermissions",
    "allow": [
      "Bash(*)",
      "Read(*)",
      "Edit(*)",
      "Write(*)",
      "MultiEdit(*)",
      "Glob(*)",
      "Grep(*)",
      "LS(*)",
      "Task(*)",
      "WebFetch(*)",
      "WebSearch(*)",
      "mcp__*"
    ],
    "deny": [
      "Bash(rm -rf /)",
      "Bash(git push --force origin main)"
    ]
  }
}
```

---

## 4. Grok Build (`grok` / `cursor-agent` 2.0+, `~/.grok/config.toml` or `.grok/config.toml`)

1. **Folder trust:** Interactive project hooks, skills, and MCP/LSP configs require folder trust (`--trust` or `/hooks-trust`).
2. **CLI autonomy flags (headless & TUI):**
   - `--always-approve` (alias `--yolo`, or `--permission-mode bypassPermissions`) skips interactive tool-approval prompts (deny rules, hooks, and admin locks still apply).
   - Scoped rules: `--allow "Bash(npm*)"` / `--deny "Bash(rm -rf *)"` (repeatable; deny wins).
   - Sandbox isolation: `--sandbox <profile>` (or `enabled` / `disabled`).
3. **Config permissions:** Define persistent `[permission]` rules in `~/.grok/config.toml` or project `.grok/config.toml` rather than blanket-trusting untrusted directories.

---

## 5. Project Autonomous Workflow Config (Optional)

For projects using a structured spec/planning runner (`.planning/config.json` or equivalent project config), record explicit autonomy and verification gates in config rather than ad-hoc prompts:

```json
{
  "mode": "autonomous",
  "parallelization": true,
  "commit_docs": true,
  "workflow": {
    "auto_advance": true,
    "human_verify_mode": "gate-only",
    "use_worktrees": true
  }
}
```

---

## 6. Agent Command Hygiene Rules to Prevent Prompt Fallbacks

1. **Use Native File Tools Over Shell Redirection**: Always use `read_file`, `edit_file`, and `write_file` instead of `cat << 'EOF'` or `sed -i`.
2. **Lead with Allowlisted Binary Names**: Avoid leading with inline shell assignments (`FOO=1 cargo test`); either pass flags or prefix with `env FOO=1` when `command(env)` is allowlisted.
3. **Use Native Timers Over Shell `sleep`**: Use the native `schedule` tool for polling rather than `sleep 30 && gh pr list`.
