# Implementation plan

Every new ticket ends with an implementation plan in a collapsed expand. Humans read the sections above it; the plan is for the agent that later implements the ticket. Write it for a weaker agent with no access to this conversation: every fact it needs is in the plan, and every decision is already made.

## Format

`jira.sh` turns each `<details><summary>Title</summary>` … `</details>` block into a collapsed Jira expand and fails if one doesn't appear. Write the opening tag on one line, at the top level (not indented into a list), with blank lines around both tags, so the markdown inside renders. Nest no `<details>` inside it.

```markdown
<details><summary>🤖 Implementation plan (for agents)</summary>

### Context

- **Repo**: {GitHub repo}, base branch `{branch}`
- **Run tests**: `{command}` (backend), `{command}` (frontend)
- **Patterns to copy**: {`file:line` of the closest existing example and what to copy from it}
- **Decisions made**: {each choice settled in the interview, with its reason}
- **Out of scope**: {work this ticket leaves alone}

### PR 1 — `{conventional commit title}`

- **Goal**: {one sentence; what works after it merges}
- **Depends on**: {none | PR N}
- **Changes**:
  1. `{file:line}`: {exact change: function, field, signature, value}
- **Tests**: {test file + test names from the Tests section}
- **Verify**: {command or localhost URL, and the expected result}
- **Size**: about {N} changed lines

### PR 2 — ...

### Gotchas

- {trap from the codebase scan: migrations, feature flags, caches, generated files}

</details>
```

## PR breakdown

- **Small**: under about 400 changed lines, one concern per PR. A reviewer reads it in about 15 minutes.
- **Green**: each PR passes CI and ships on its own; it leaves `main` working.
- **Ordered**: foundations first (models and migrations, then API, then UI). Name each dependency. Dependent PRs merge as a stack (`/gh-stack`).
- **Tested**: each PR adds the tests for the code it adds; map every name in the Tests section to one PR.
- **Covering**: map every scenario to the PR(s) that deliver it. The plan is done when every scenario and every test name has a PR.

One PR is fine when the whole ticket fits the size bar.

## Detail

- Cite `file:line` for every file to change, from the codebase scan. For new files, give the path and the existing file to model it on.
- Name exact identifiers: models, fields, endpoints, components, props, settings.
- Mark guesses as "unverified" with the check that settles them.
