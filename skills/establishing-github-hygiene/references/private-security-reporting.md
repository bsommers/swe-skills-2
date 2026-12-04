# Private security reporting

Offer this as an **opt-in** when scaffolding or hardening a GitHub remote. Ask before enabling repo settings (`gh` / admin UI). Writing `SECURITY.md` in-tree is fine when the user asked to scaffold or harden.

## What “private” means

1. **`SECURITY.md`** — published policy that tells researchers **not** to open public issues for vulns and where to report instead.
2. **GitHub private vulnerability reporting** — reporters use the repo’s Security → Advisories / “Report a vulnerability” flow; maintainers get a private draft advisory instead of a public issue.
3. **Optional contact** — encrypted email or a security inbox as a fallback when GitHub reporting is unavailable (forks, mirrors, non-GitHub hosts).

Prefer (1)+(2) together on GitHub-hosted originals. Do not invent a contact address; use a real maintainer path or mark `[DECISION NEEDED]`.

## Enable private vulnerability reporting

```bash
# Status (404 / empty often means off or unsupported on this plan)
gh api "repos/OWNER/REPO/private-vulnerability-reporting" 2>/dev/null || true

# Enable (ask first; needs admin on the repo)
gh api -X PUT "repos/OWNER/REPO/private-vulnerability-reporting" \
  -H "Accept: application/vnd.github+json"

# Disable only if the user explicitly wants it off
# gh api -X DELETE "repos/OWNER/REPO/private-vulnerability-reporting" \
#   -H "Accept: application/vnd.github+json"
```

Also keep Dependabot / vulnerability alerts on when the plan allows (see `branch-protection.md`).

## Minimal `SECURITY.md` skeleton

Place at repo root (GitHub also accepts `.github/SECURITY.md`). Replace placeholders; delete unused bullets.

```markdown
# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| main / latest release | yes |
| older releases | [DECISION NEEDED] |

## Reporting a vulnerability

**Do not** open a public GitHub issue or discussion for security reports.

Preferred: use GitHub **private vulnerability reporting** on this repository
(Security tab → Advisories → Report a vulnerability), when enabled.

Fallback: email [SECURITY_CONTACT] with:
- affected version / commit
- reproduction steps or proof-of-concept
- impact assessment (if known)

We aim to acknowledge reports within [SLA_DAYS] business days and will
coordinate a fix and disclosure timeline with you. Please give us a
reasonable window before any public disclosure.
```

## Checklist

- [ ] `SECURITY.md` (or `.github/SECURITY.md`) present and linked from README
- [ ] Private vulnerability reporting enabled when authorized
- [ ] Contact path is real (no placeholder left in a shipped repo)
- [ ] CONTRIBUTING points vulnerability reports at `SECURITY.md`, not Issues
- [ ] Public issue templates do not invite “security bug” as a normal bug type without a redirect
