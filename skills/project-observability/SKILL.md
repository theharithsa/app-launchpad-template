---
name: project-observability
description: Maintain Dynatrace runtime and delivery instrumentation. Use when adding or verifying signals for a project change. Do not use for standalone exploratory queries.
---

# Project Observability

- Read the actual service identity, initialization and recovery paths. [Service context](../../.agents/skills/app-launchpad/references/services.md).
- Apply Dynatrace RUM, OTel, durable events and SDLC contracts. [Signal contract](../../.agents/skills/app-launchpad/references/observability.md).
- Verify each applicable signal at the authorized destination. [Evidence authority](../../.agents/skills/app-launchpad/references/evidence.md).
- List the selected signal owner for each service and verify the actual ingest destination and evidence with dt-obs.

For mobile release work, use the [iOS and Android RUM checks](../../.agents/skills/dt-obs/references/mobile.md) and record consent, symbolication, searchability and request correlation for the distributed build.
