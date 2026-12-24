# Service inventory

The machine-readable architecture inventory is [catalog.json](../skills/catalog.json) → `services`. The only implemented module in this template is foundation-tooling; consumer app services are added for the actual architecture.

Use the [service ownership and continuation contract](../.agents/skills/app-launchpad/references/services.md), [catalog schema](../schemas/catalog.schema.json) and [synthetic service example](../examples/web/service-skill.md). Review inventory completeness against actual source/runtime/deployment boundaries; automated validation covers declared mappings only.

## Service ownership in pull requests

The foundation check compares each source path with the base and proposed service inventories. Changes under a registered path require substantive edits to that service’s registered skill and continuation. A move between services affects both. Retain an owner’s records when retiring source. Unmapped changes still require a registered repository skill. Check the committed candidate with `python3 scripts/check_foundation.py --pr-base origin/main`.
