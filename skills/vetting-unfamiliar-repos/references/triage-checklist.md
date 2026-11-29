# Unfamiliar Repository Static Triage Checklist

Read-only sweep recipes and report template for `vetting-unfamiliar-repos`. Prefer `git grep`, `find`, and stdlib `python3` so every check works without extra tools installed.

## 1. Surface & Provenance Pass

```bash
ls -la
git remote -v && git log -n 10 --oneline
ls -la .git/hooks/                     # flag anything other than *.sample
find . -maxdepth 4 -not -path './.git/*' -type f \
  \( -name '*.so' -o -name '*.dylib' -o -name '*.dll' -o -name '*.exe' -o -name '*.a' -o -name '*.wasm' \)
```

Also inspect:
- `README*`, `SECURITY.md`, `Makefile`, `scripts/*`
- Package manifests & lockfiles (`go.mod` `replace` directives, `package.json` `scripts`, `Cargo.toml` `build.rs` / `[patch]`, `pyproject.toml`)
- Main entrypoints (`cmd/*/main.go`, `src/main.*`, `index.*`, CLI root hooks)

## 2. Track A — Network, Telemetry, Updates & Credentials

- **Telemetry default & consent:** check whether telemetry is opt-in OFF by default, whether `DO_NOT_TRACK` is honored, and whether any default telemetry endpoint is compiled in.
- **Startup / update checks:** check `main`, root CLI hooks, and release/update modules for automatic version pings on startup vs explicit user-invoked upgrade commands.
- **Outbound URLs / IPs & lazy downloads:**
  ```bash
  git grep -n -E 'https?://|wss?://|ftp://|net\.Dial|http\.(Get|Post|NewRequest)' -- ':!*_test.*' ':!docs/*'
  ```
  Flag undocumented endpoints, hardcoded public IPs, or lazy first-run model/binary fetches (verify checksum/TLS enforcement and offline opt-out flags).
- **Sensitive paths & env access:**
  ```bash
  git grep -n -E '\.ssh|\.aws|\.kube|/etc/passwd|os\.Environ|keychain|cookies' -- ':!*_test.*'
  ```
  Verify whether hits are path-confinement guards, SAST/contract rules, env-stripping filters, or real reads.

## 3. Track B — Execution, Hooks, FFI & Obfuscation

- **`init()` / import-time hooks & process spawning:**
  ```bash
  git grep -n -E '^func init\(|exec\.Command|syscall\.Exec|os\.StartProcess|sh -c|bash -c|cmd /c|powershell' -- ':!*_test.*'
  ```
- **Repo-config execution gates:** if the tool loads repo-local `.yaml`/`.json` plugins, transforms, or native libraries (`dlopen`), verify they are disabled unless explicitly opted in by the user/env.
- **FFI / CGO / unsafe:** inspect `import "C"`, `unsafe`, ctypes, or raw bindings for justified purpose.
- **Obfuscation & hidden characters:**
  ```bash
  git grep -n -E 'base64|DecodeString|eval\(|exec\(' -- ':!*_test.*'
  git grep -n -E '[A-Za-z0-9+/=]{200,}' -- ':!*_test.*'
  python3 -c '
  import pathlib
  bidi = set(range(0x202A, 0x202F)) | set(range(0x2066, 0x206A)) | {0x200E, 0x200F, 0x061C, 0x200B, 0xFEFF}
  hits = [str(p) for p in pathlib.Path(".").rglob("*") if p.is_file() and ".git" not in p.parts and any(ord(c) in bidi for c in p.read_text(errors="ignore"))]
  print("hidden_unicode_hits:", len(hits), hits[:20])
  '
  ```

## 4. Track C — Persistence, Listeners & Side Effects

- **CLI root hooks (`PersistentPreRun` / `PersistentPostRun`) & `install` / `init` / `daemon`:** list every write outside the repo (`$HOME` dotfiles, agent configs, `.git/hooks`, `LaunchAgents`, `systemd/user`, `schtasks`).
- **Default listener exposure:** verify Unix socket permissions (`0600` in `0700` dir) vs TCP (`127.0.0.1` vs `0.0.0.0`), bearer token enforcement on non-loopback binds, constant-time token comparison, and `Origin`/`CORS` guards.
- **Path confinement:** verify symlink/junction resolution (`EvalSymlinks`) and root containment checks on any file read/write/delete APIs.

## 5. Call-Site Verification & Report Template

For every candidate hit, read the surrounding function to classify:
1. **Live sink** (reachable by default or via normal flags)
2. **Opt-in gated feature** (document exact flag/env required)
3. **Defensive guard / SAST rule / test fixture** (non-issue; note briefly as evidence of hygiene)

Report structure:
```markdown
## What It Does
- Purpose, primary language/stack, architecture, entrypoints, build/runtime deps.

## Safety Verdict: <Safe to build/run | Safe with caveats | Do not run>

| Area | Status | Evidence (`file:line`) |
|---|---|---|
| Git & repo hygiene | ... | ... |
| Telemetry & updates | ... | ... |
| Outbound network & downloads | ... | ... |
| Sensitive paths & env | ... | ... |
| Execution, init(), CGO/FFI & obfuscation | ... | ... |
| Persistence, listeners & confinement | ... | ... |

### Caveats / Trust Boundaries
- ...

### Not Verified
- ...
```
