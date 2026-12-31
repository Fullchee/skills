---
id: TASK-9
title: Consolidate dev-tools and bring its ideas into this repo
status: To Do
assignee: []
created_date: '2026-12-31T13:53:54Z'
updated_date: '2026-12-31T13:54:01Z'
field_updated_at:
  content: '2026-12-31T13:54:01.087Z'
labels:
  - needs-info
dependencies: []
type: task
ordinal: 8000
workflow_history:
  - at: '2026-12-31T13:53:55Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The dev-tools ideas are spread over three places: open pull requests in the private `dev-tools` repo, the temporary `dev-tools-explained` repo, and this repo. One finished source makes it possible to see how the skills evolved and to reuse the best ideas here.

Do the steps in this order, because each one needs the result of the step before it:

1. Merge all open `dev-tools` pull requests.
2. Finish the move of `dev-tools-explained` into `dev-tools`.
3. Delete the `dev-tools-explained` repo.
4. Add a timeline view of all the skills.
5. Bring all the ideas from `dev-tools` into this repo.

Facts found on 2026-12-31:

- Some of the pull requests conflict with `main`, and some are drafts stacked on another pull request. Merge each stack from the bottom.
- `dev-tools` already holds a newer copy of the site in `artifacts/dev-tools-explained/`. Do not copy the old repo over it. Compare the two and move only what is missing.
- The old repo has files that the copy does not have, such as research notes, plans and the merge-pr guide. Some of them were possibly dropped on purpose. It also has one branch that is not merged into its `main`.
- Both repos have skills with the same name, such as `triage`, `wizard`, `fix-ci` and `grilling`. Compare each pair and merge the ideas. Do not overwrite the version in this repo.

This repo is public and `dev-tools` is private. Rewrite each idea without company names, ticket keys, internal links or team data.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every dev-tools pull request that was open at the start is merged, and the dev-tools check command passes on main
- [ ] #2 Each file and unmerged branch that exists only in dev-tools-explained is moved to dev-tools or listed in a task comment as dropped, with the reason
- [ ] #3 The site builds and its tests pass from the dev-tools repo, and no dev-tools file links to the dev-tools-explained repo
- [ ] #4 The dev-tools-explained repo is deleted, after the three criteria above are met
- [ ] #5 A timeline view shows every skill in date order, and each entry links to its skill page
- [ ] #6 A task comment lists every dev-tools skill, hook, rule and command as adopted, already covered or skipped, with a reason for each skip
- [ ] #7 Every adopted idea is on main in this repo, with tests for each script and hook
- [ ] #8 No company name, ticket key, internal link or team data from dev-tools is added to this repo
<!-- AC:END -->

## Questions & answers

<!-- SECTION:QUESTIONS:BEGIN -->
### Q1

Asked 2026-12-31T13:54:01Z by @claude

> Where does the timeline view go: the site in this repo, the dev-tools site, or both? And does it show the date each skill was added, or every change to it?
<!-- SECTION:QUESTIONS:END -->
