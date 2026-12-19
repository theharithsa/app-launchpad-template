---
name: app-launchpad
description: Build or adopt an issue-to-release workflow for web, backend, iOS, and Android apps. Use when starting an app, adopting or resuming App Launchpad delivery, or preparing a mobile build, store release, or rollout recovery. Do not use for standalone incident queries or unrelated code changes.
metadata:
  version: "1.20.0"
---

# App Launchpad

## Start or resume

1. Inspect AGENTS.md, Git status/remotes, the handoff and current issue/PR. Apply [safety and decision authority](references/safety.md) and use [discovery](references/discovery.md) for missing decisions. Continue authorized local implementation and checks while remote access, configuration or approval is pending.
2. For a new repository, confirm the owner, name, visibility and empty destination. Generate from [app-launchpad-template](https://github.com/theharithsa/app-launchpad-template) by default and record the source version and commit. Before reporting a new web or mobile app setup complete, run [GitHub and Pipeline onboarding](references/onboarding.md). For an existing repository, follow [adoption](references/github-release.md#adopt-or-audit-the-workflow). Record pending adoption when GitHub is unavailable or the work is local-only.
3. Follow the [delivery path that matches the project](references/github-release.md#choose-the-delivery-path). Use issue-linked PRs and checks sized to the risk. Use the [selected GitHub Project](references/github-projects.md) when the project tracks work there. For iOS and Android builds, store releases, and operations, follow [mobile PR verification](references/mobile-checks.md) and [app delivery](references/mobile-delivery.md).
4. For every update in an App Launchpad project, use the repository catalog and complete [skill maintenance](references/services.md#maintain-skills-on-every-update) under `skills/` in the same change. For new app work, prove an end-to-end slice with real checks for the chosen stack.
5. For an app with a public website, apply the [public entry and recovery contract](references/product-launch.md#public-entry-and-recovery). For new or materially changed public guides, complete the [first-time reader walkthrough](references/product-launch.md#first-time-reader-walkthrough). Use [completion](references/completion.md) to record results and remaining dependencies.

## Task routing

In a template checkout, use the listed project checklist from skills/. The policy references also work from an installed copy.

| Task | Policy owner | Repository checklist |
| --- | --- | --- |
| Product, stack, architecture decisions | [Discovery](references/discovery.md) | `project-design` |
| UI, API, auth, data and dependencies | [Build](references/build.md) | `project-implementation` |
| Test suites and real execution | [Testing](references/testing.md) | `project-testing` |
| Dynatrace RUM/OTel/events/SDLC | [Observability](references/observability.md) | `project-observability` |
| GitHub Project, issue types, roadmap, Kanban, milestones and sprints | [Project tracking](references/github-projects.md) | |
| CI, releases and recovery for repositories and mobile apps | [GitHub delivery](references/github-release.md), [release closeout](references/github-release.md#close-out-a-published-version), [iOS and Android](references/mobile-delivery.md) | `project-deployment` |
| PR documentation, public guides, launch media, and GitHub Pages | [Documentation and launch](references/product-launch.md) | `project-documentation` |
| Resume or hand off | [Completion](references/completion.md) | `project-handoff` |
| Trust, secrets, cost, authorization, delegation | [Safety](references/safety.md) | |
| Evidence states and signal authority | [Evidence](references/evidence.md) | |
| Per-service skills and continuation | [Services](references/services.md) | |
| Useful Ian/Xiaohei images in docs/sites/app content | [Illustrations](references/illustrations.md) | |
