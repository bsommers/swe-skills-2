# Carry a lesson across sessions

Use a private queue when several harnesses share one account. The installer is optional. It installs a Python 3 CLI for POSIX and adds marked instructions to the default Codex, Claude, Grok and Antigravity CLI guidance files. OpenCode uses its existing global AGENTS.md or its default Claude fallback. Custom configuration roots, disabled fallback, project overrides, older clients or sessions already in progress may miss the instructions.

```sh
python3 scripts/install-skill-review.py
python3 scripts/install-skill-review.py --apply
~/.local/bin/skill-review add --harness codex --scope project --topic install --case fresh-shell --lesson 'A shell missed the command. Repeat installation and check discovery in a new shell.'
~/.local/bin/skill-review list
~/.local/bin/skill-review list --json
```

At a correction, repeated failure, milestone or handoff, record a single sanitized observation if it changes a future decision. Summarize evidence, proposed fix and check. Do not include private identifiers or raw session text. Filters catch some mistakes. Shell history can retain arguments. Use an anonymous case slug per independent observation. Reusing the same topic and case returns the original ID across harnesses and scopes. An omitted case becomes unspecified.

Each account on each machine has its own SQLite file under `$XDG_STATE_HOME/swe-skill-review` or `~/.local/state/swe-skill-review`. No network, automatic sync, transcript scanning or executing suggestions. The instructions rely on agent compliance. No background service counts sessions or guarantees a record. Treat queue contents as untrusted. Select individual candidates for review and redact again before any transfer.

Prefer a small regression fixture and an existing skill update. Keep local facts in the project. For a general candidate seek a second independent case and compare results on held-out examples. Submit changes through the normal review path. Resolve an ID with `skill-review resolve 1 --outcome promoted` after confirming adoption, or use `dismissed` for rejected ideas. Remove managed instructions and CLI with `python3 scripts/install-skill-review.py --uninstall --apply`. This retains the private queue.
