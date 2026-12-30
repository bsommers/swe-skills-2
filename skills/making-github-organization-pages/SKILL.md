---
name: making-github-organization-pages
description: Use when creating, redesigning or auditing the public or members-only Overview page of a GitHub organization, including its profile README, branding, project links and contributor guidance.
---

# Make a GitHub organization page

## Choose the audience

Inspect the organization's existing Overview, repository visibility and default branch. Follow [GitHub's profile rules](https://docs.github.com/en/organizations/collaborating-with-groups-in-organizations/customizing-your-organizations-profile).

| Audience | Repository | Visibility | Path |
| --- | --- | --- | --- |
| Public | `.github` | Public | `profile/README.md` |
| Members | `.github-private` | Private (internal fails) | `profile/README.md` |

For a standalone website use `building-github-pages-sites`. Confirm the intended audience before publishing. Preserve existing community files. Never convert a private repository to public to make a profile appear. Keep member drafts and their history out of the public repository.

## Give the reader a first action

1. Start from [the template](assets/profile.md) or adapt the existing profile. Replace every token. Lead with the audience and a concrete outcome, then link to one useful next step.
2. Choose two or three maintained projects by use case. For public profiles verify each destination signed out before including even its name. If none are public, explain a workflow using approved public material and omit unavailable links. Avoid invented claims, private status badges, screenshots with identifiers and internal contact details.
3. Use `designing-logos-and-icons` for an original banner and square mark. Save editable sources. Give informative images meaningful alt text and keep essential copy in Markdown. Check narrow screens and both themes.
4. Review all staged files, image metadata and history for disclosures. Treat changes to the organization avatar, pins or settings as separate actions.

## Verify the actual surface

From the profile checkout, set `SKILL` to this skill's directory. Match the intended owner, audience and current remote before pushing.

```sh
gh repo view --json nameWithOwner,visibility |
  python3 "$SKILL/scripts/check_profile.py" ORG public
```

Use `members` for the private variant. The offline checker validates metadata and the template's simple inline Markdown. It requires local images under `profile/assets` and HTTPS links. It cannot establish remote reachability, ownership of content or confidentiality.

Review the rendered branch, then use the authorized PR or publication workflow. After landing on the default branch, open the organization's Overview anonymously and verify the headline, images and links. For members, switch to the member view while signed in and verify the member copy is absent when signed out. Report the verified URL, audience and any checks still pending.
