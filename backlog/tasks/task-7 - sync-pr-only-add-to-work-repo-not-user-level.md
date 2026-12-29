---
id: TASK-7
title: 'sync-pr: only add to work repo, not user level'
status: Done
assignee:
  - '@Fullchee'
created_date: '2026-12-27T01:48:43Z'
updated_date: '2026-12-29T20:57:05Z'
field_updated_at:
  status: '2026-12-29T20:57:05.359Z'
  assignee: '2026-12-29T20:57:05.359Z'
  labels: '2026-12-29T20:57:05.359Z'
  content: '2026-12-29T20:57:05.359Z'
labels:
  - enhancement
dependencies: []
references:
  - https://github.com/Fullchee/skills/issues/7
ordinal: 7000
workflow_history:
  - at: '2026-12-27T01:48:44Z'
    status: To Do
  - at: '2026-12-29T20:57:05Z'
    from: To Do
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
When running `add-skills-fullchee` in chezmoi repo, only add `sync-pr` to work repo. Don't add at user level.
<!-- SECTION:DESCRIPTION:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Deleted the sync-pr skill instead of moving it. The add-skills-fullchee command no longer exists, and the sync-pr shell command covers the same work.
<!-- SECTION:FINAL_SUMMARY:END -->
