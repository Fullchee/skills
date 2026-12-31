---
id: TASK-9
title: Consolidate dev-tools and bring its ideas into this repo
status: To Do
assignee: []
created_date: '2026-12-31T13:53:54Z'
updated_date: '2026-12-31T14:14:55Z'
field_updated_at:
  labels: '2026-12-31T14:14:36.213Z'
  content: '2026-12-31T14:14:55.110Z'
labels:
  - needs-triage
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
4. Explain each skill on its explainer page. Use a timeline of what happens when you run the skill, but only where a timeline helps the reader understand the skill. Reference skills, such as `codebase-design`, possibly need another form.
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
- [ ] #5 Every skill in the dev-tools explainer and on the site of this repo has a page that explains what the skill does
- [ ] #6 Where a timeline helps to explain the skill, the page shows each step in run order, from the command to the result, with who acts (you, the agent or a script)
- [ ] #7 A task comment lists the skills that have no timeline, with the reason and the form used instead
- [ ] #8 Each explanation matches the current SKILL.md of its skill, including the points where the skill waits for you
- [ ] #9 A task comment lists every dev-tools skill, hook, rule and command as adopted, already covered or skipped, with a reason for each skip
- [ ] #10 Every adopted idea is on main in this repo, with tests for each script and hook
- [ ] #11 No company name, ticket key, internal link or team data from dev-tools is added to this repo
<!-- AC:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @Fullchee
created: 2026-12-31T14:14:55Z

---

A skill does not need a timeline if a timeline does not help to explain what the skill does.

---
<!-- COMMENTS:END -->

## Questions & answers

<!-- SECTION:QUESTIONS:BEGIN -->
### Q1

Asked 2026-12-31T13:54:01Z by @claude

> Where does the timeline view go: the site in this repo, the dev-tools site, or both? And does it show the date each skill was added, or every change to it?

Answered 2026-12-31T14:14:35Z by @Fullchee

> The timeline is the explainer. It shows what happens, step by step, when you run the skill. It does not show dates or the history of the skill.
<!-- SECTION:QUESTIONS:END -->
