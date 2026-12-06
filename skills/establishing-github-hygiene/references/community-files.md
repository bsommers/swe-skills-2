# Community Files & Contract Verification

## Minimum Hygiene File Set

| File | Key Contents |
|---|---|
| `CODE_OF_CONDUCT.md` | Contributor Covenant 2.1 + confidential maintainer contact/report link |
| `CONTRIBUTING.md` | Branching from `main`, default merge style (e.g. squash), local `./scripts/verify.sh` gate, security/portability rules, `CHANGELOG.md` expectation |
| `SECURITY.md` | Supported versions, in-scope vs out-of-scope components, accepted advisories (if any), private GitHub Security Advisory link |
| `CHANGELOG.md` | Keep a Changelog format (`[Unreleased]` + tagged releases) |
| `LICENSE` | Full license text matching manifest (`package.json` `"license"`, `pyproject.toml`, `Cargo.toml`) |
| `.github/CODEOWNERS` | Default owner (`* @OWNER`) |
| `.github/PULL_REQUEST_TEMPLATE.md` | Summary + checklist for local verify, security invariants, docs/changelog, and portability |
| `.github/ISSUE_TEMPLATE/config.yml` | `blank_issues_enabled: false` + link to private security reporting |
| `.github/ISSUE_TEMPLATE/bug-report.yml` | Structured bug form warning against pasting secrets/keys |
| `.github/ISSUE_TEMPLATE/feature-request.yml` | Structured enhancement form |
| `.github/dependabot.yml` | Grouped weekly updates for `github-actions` and package manifests |

## Integration Contract Test Pattern

Add a check inside `tests/integration/` (run by `./scripts/verify.sh` and CI) so missing hygiene files or unpinned Actions fail locally before push:

```python
import pathlib, re

required = [
    "LICENSE", "CODE_OF_CONDUCT.md", "CONTRIBUTING.md", "SECURITY.md", "CHANGELOG.md",
    ".github/CODEOWNERS", ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/dependabot.yml", ".github/workflows/ci.yml",
    ".github/ISSUE_TEMPLATE/config.yml",
]
for rel in required:
    assert pathlib.Path(rel).is_file(), f"missing hygiene file: {rel}"

ci_text = pathlib.Path(".github/workflows/ci.yml").read_text(encoding="utf-8")
uses_lines = [line.strip() for line in ci_text.splitlines() if "uses:" in line]
assert uses_lines, "no uses: lines found in ci.yml"
for line in uses_lines:
    assert re.search(r"@[0-9a-f]{40}\b", line), f"unpinned GitHub Action: {line}"
```

Always check local clean-clone behavior before committing:
- `TMPDIR` defaults should fall back to standard OS temp dirs (`/tmp` or `os.tmpdir()`), never machine-specific paths.
- Offline smoke tests should create a temporary fixture/key file under `mktemp -d` rather than assuming `$HOME` dotfiles exist on CI runners.
