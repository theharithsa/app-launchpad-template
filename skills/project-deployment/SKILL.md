---
name: project-deployment
description: Prepare, execute and verify authorized releases and rollback. Use when publishing, deploying or restoring a checked App Launchpad candidate. Do not use for ordinary feature implementation.
---

# Project Deployment

- Read the service operations context and release impact plan. [Service context](../../.agents/skills/app-launchpad/references/services.md).
- Resolve provider/environment/identity and authorization. [Boundaries](../../.agents/skills/app-launchpad/references/safety.md).
- Follow current-head checks, immutable delivery and rollback steps. [Release procedure](../../.agents/skills/app-launchpad/references/github-release.md).
- For iOS and Android, verify the build, signing, store track, device installation, and rollout evidence. [Mobile delivery](../../.agents/skills/app-launchpad/references/mobile-delivery.md).
- Verify publication and finish the milestone and Project [closeout](../../.agents/skills/app-launchpad/references/github-release.md#close-out-a-published-version).
- Record source/deployment/runtime states separately. [Evidence](../../.agents/skills/app-launchpad/references/evidence.md).
- Match the checked artifact or source to the release candidate and record the least-risk recovery target before promotion.

Require the [mobile PR gates](../../.agents/skills/app-launchpad/references/mobile-checks.md) before approving a mobile candidate. Use the shipped artifact for promotion and record store, install and runtime outcomes in closeout.
