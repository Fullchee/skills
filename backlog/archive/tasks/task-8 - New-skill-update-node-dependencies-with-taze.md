---
id: TASK-8
title: 'New skill: update node dependencies with taze'
status: To Do
assignee: []
created_date: '2026-12-27T01:48:44Z'
updated_date: '2026-12-27T02:48:44Z'
field_updated_at:
  labels: '2026-12-27T02:48:44.284Z'
  content: '2026-12-27T02:48:44.284Z'
labels:
  - wontfix
dependencies: []
references:
  - https://github.com/Fullchee/skills/issues/8
ordinal: 8000
workflow_history:
  - at: '2026-12-27T01:48:45Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Problem Statement

As a maintainer of node projects, I want a repeatable agent skill that updates node dependencies using taze (https://github.com/antfu-collective/taze), so that dependency updates are consistent and safe across repos.

## Solution

Create a new user-invocable skill that wraps taze to check and apply node dependency updates, with sensible safety gates. The skill author MUST run a grilling session (via the grilling skill) before writing the skill, to resolve open scope questions.

## User Stories

1. As a developer, I want to invoke the skill to check for outdated dependencies, so that I can see what needs updating.
2. As a developer, I want the skill to apply minor and patch updates, so that I stay current with low risk.
3. As a developer, I want the skill to handle major updates explicitly, so that breaking changes are not applied silently.
4. As a developer, I want the skill to work in monorepos and workspaces, so that all packages are covered.
5. As a developer, I want the skill to verify updates with tests/lint/typecheck, so that broken updates are caught.
6. As a developer, I want the skill to summarize what changed, so that I can review or include it in a PR description.
7. As a skill author, I want to run a grilling session first, so that scope questions (package managers, modes, safety gates, majors, triggers, output) are resolved before implementation.

## Implementation Decisions

- The skill author MUST run a grilling session (grilling skill) to resolve: scope (node only vs bun/pnpm/yarn workspaces/monorepos), mode (check-only default vs apply, interactive vs non-interactive flags), safety gates (tests/lint/typecheck, revert on failure, lockfile handling), major-bump policy, trigger and arguments, and output format.
- New skill lives under the existing skills-by-group layout with a SKILL.md following repo conventions (frontmatter name/description, user-invocable).
- Wrap taze (npx taze) rather than reimplementing version resolution.
- Keep the repo plugin manifest in sync so the new skill is installable (follow the existing plugin-sync check as prior art).
- No ADRs or domain glossary entries exist in this repo; proceed without them.

## Testing Decisions

- Good tests verify external behavior (skill invocation on a fixture package.json produces the expected taze invocation, diff, and report), not implementation details.
- Test seam: the new skill workflow itself (single seam); reuse the existing plugin-sync check as validation prior art.
- Manual verification: run the skill on a fixture project and confirm check output, apply behavior, and safety-gate behavior match the grilled decisions.

## Out of Scope

- Non-node ecosystems.
- Automated/periodic dependency updates (e.g. Dependabot replacement) unless the grilling session decides otherwise.
- Publishing or releasing updated packages.

## Further Notes

- taze reference: https://github.com/antfu-collective/taze
- The requester explicitly deferred grilling; the grilling session is therefore part of the implementation work, not a prerequisite of this ticket.
<!-- SECTION:DESCRIPTION:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @claude
created: 2026-12-27T02:48:44Z

---

Rejected after a grilling session: Renovate already automerges minor and patch updates across the owner's Node repos. A second updater would duplicate its grouping, pinning and release-age rules.

---
<!-- COMMENTS:END -->
