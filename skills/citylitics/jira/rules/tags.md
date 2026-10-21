# Sequence tags and codebase scan

An epic's Gherkin lines carry sequence tags; each numbered tag (e.g. `[B1]`) is one ticket.

| Tag | Ticket type | Scan |
|---|---|---|
| B# | backend | `app/*/models.py`, `app/*/views.py`, `app/*/serializers.py`, `app/*/urls.py` |
| F# | frontend | `frontend/src/**/*.tsx`, `frontend/src/**/*.ts`, `frontend/src/**/*.jsx` |
| T# | mock/test data | like B#, from the test/data angle |
| P# | patch: behavior not honored or broken | anywhere |
| S# | research / spike / pivot | anywhere |
| D# | documentation | skip (user driven) |

- A tag sits on the `Given` / `When` / `Then` line that best describes that ticket's work. One scenario can carry several tags on different lines.
- An unnumbered tag stacked after a numbered one is supporting work in the same ticket: `[F1][B]` is a frontend ticket with some backend work.

## Scan procedure

1. Extract key nouns from the tag's scenario lines (model names, feature terms, action verbs).
2. `grep -rl {term} {scan paths}` for each term.
3. Cite relevant matches as `` `file:line` ``; with no match, write "not from existing code".

## Approach section

One group per scenario. Scenarios come from the epic only, never from scan results.

```markdown
## Approach

**[Scenario 1]**
- ai-proposal: {implementation hint} — {`file:line` | "not from existing code"}
- ai-proposal: {additional hint if applicable} — {`file:line` | "not from existing code"}

**[Scenario 2]**
- ai-proposal: {implementation hint} — {`file:line` | "not from existing code"}
```
