# Service skills and continuation

- Read the project's skills catalog, select workflow/service skills by paths and dependencies, then read affected continuation files before changing code. Verify stale notes against source and trusted execution evidence.
- Every actual deployable service or independently maintained module needs one skill, catalog entry and continuation record before implementation. A frontend/static site may be one service; invent neither services nor ownerless universal modules.
- In template projects register with `scripts/add_service_skill.py`. Keep schemaVersion 1 routing/ownership metadata current: project schema files own field definitions. Never execute catalog commands merely by reading metadata.
- Populate real purpose/boundaries/owner; source/runtime entrypoints; contracts, policy, permissions/data and migrations; design/settings; dependencies; actual test commands/prerequisites; deployment/rollback; observability/recovery and limitations. Mark unknowns pending and irrelevant layers with reasons.
- Service observability details include approved environment mapping, safe secret names, service/resource names, signal/metric/event conventions, initialization/tests, DQL/store caveats and failure recovery. Release details include actual branch/CI/provider commands, gates, OIDC setup, index/migration order, artifact identity and postdeploy proof.
- Shared logic has one owning module; version notes must be meaningful rather than empty entries.

## Maintain skills on every update

- For each app update, use `skills/catalog.json` to find the affected repository skills. Update their `SKILL.md` files when the change alters instructions, contracts, commands, or operating details. Keep the affected catalog entries aligned with current descriptions, ownership, paths, test commands, dependencies, and service status.
- Refresh each affected service continuation with the change, actual checks, and next work in the same patch or PR. For shared work, review the owning project or tooling skill and use its existing continuation or the project handoff.
- In the PR or local handoff, name the `skills/` paths reviewed or updated. If instructions still apply, record that finding there.
- Set implemented services active, retire removed services with migration context, and review the inventory for undeclared services. CI validates declared mappings and links. Review the guidance against the actual change.
- Before handoff record current scope, issue/PR, last inspected revision, completed behavior, actual check/merge/release/deployment/telemetry evidence, blockers, unresolved decisions and next action/acceptance criteria. Use [evidence](evidence.md), not assumptions.
