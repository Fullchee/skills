---
applyTo: ".skill-only/**"
paths: ".skill-only/**"
---

# Jira Codebase Context Standards

## Tag-to-Filepath Suggested Routing

```
B#       → app/*/models.py, app/*/views.py, app/*/serializers.py, app/*/urls.py
F#       → frontend/src/**/*.tsx, frontend/src/**/*.ts, frontend/src/**/*.jsx
T#       → like B# but from test/data angle
P#       → * (it's a bug, could be anywhere)
S#       → * (research/spike — could be anywhere)
D#       → skip (user driven)
```

## Scan Procedure

1. Extract key nouns from scenario lines (potentialmodel names, feature terms, action verbs).
2. `grep -r {term} {routed paths} -l` for each extracted term.
3. Cite relevant matches as `` `file:line` ``; if no match → write `"not from existing code"`.

## Epic — Tag Justification Block

Append to `h2. References` after all other reference content. Full template shape:

```markdown
**Tag Justifications**
- [{Tag#}] {reason this tag type was chosen} — {`file:line` | "not from existing code"}
- [{Tag#}] {reason this tag type was chosen} — {`file:line` | "not from existing code"}
```

**Guard:** Never modify scenario wording. Justifications are additive — References section only.

## Ticket — Approach Section Format

Populate `## Approach` in each stub. One group per scenario in the stub. Full template shape:

```markdown
## Approach

**[Scenario 1]**
- ai-proposal: {implementation hint} — {`file:line` | "not from existing code"}
- ai-proposal: {additional hint if applicable} — {`file:line` | "not from existing code"}

**[Scenario 2]**
- ai-proposal: {implementation hint} — {`file:line` | "not from existing code"}
```

**Guard:** `## Scenarios` content is derived from the epic only — never from codebase scan results.
