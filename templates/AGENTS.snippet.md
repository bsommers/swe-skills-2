## Engineering skills

This repo uses the swe-skills library. Start with the `using-swe-skills` skill (`/eng <task>`) to choose the 1–3 skills relevant to the task and to size the process (tool / app / system).

- **Discover local tools & VMs first (`using-local-tool-registry`):** Query `python3 ${TOOL_REGISTRY_SKILL_DIR}/scripts/tool-registry.py recommend --task "<task>"` to use local sandboxes (`running-agents-in-sandboxes`), VMs, and static analyzers.
- **Local CI first (`running-local-ci`):** Execute all builds, linters, and test suites locally (`scripts/verify.sh`, or your local test runner) before pushing. Conserve hosted CI minutes as a standing rule unless explicitly overridden.
- **Verify before claiming:** Run the gate commands below and show their output.
- **Ask before outward actions:** Confirm before push, tag, publish, delete, or writes outside this repo.

### Gate commands
<!-- replace with this project's exact commands -->
```bash
# verify: ./scripts/verify.sh --quick
# test:   <command>
# lint:   <command>
# docs:   <command>
```
