# Bugs, tech debt and improvements

Jira automation runs once, on creation, keyed on issue type + label; `jira.sh` then re-applies your draft over its template. Automation also prepends to the title, so pass titles without the automation prefix.

| Kind | `jira.sh create` flags | Automation prefix | Title | Template |
|---|---|---|---|---|
| P1 incident | `--bug --label P1` | `[INCIDENT][P] - `, priority Highest | `{feature} {broken in what way}` | Bug |
| P2 bug (default) | `--bug` | `[P] - `, adds label `P2` | `{feature} {broken in what way}` | Bug |
| P3 tech debt | `--bug --label P3` | `[I#C#][P] - `, labels reset to `tech-debt` + `P3` | `[I#C#] {component/behavior} — {so that\|causing} {outcome}` | Debt / Improvement |
| Improvement | `--improvement` | `[I#C#][] ` | `[I#C#] {Improve\|Modernize\|Migrate} {component/system} — so that {outcome}` | Debt / Improvement |

- Never combine `P1` and `P3`. The P3 branch wipes other labels, so add `bug-untestable` / `bug-unrelated-to-product-behavior` only to P1/P2 bugs.
- P3 and Improvement: automation prepends a literal `[I#C#][…]` placeholder, so the created title reads `[I#C#][] [I2C1] …`. Right after `create`, run `jira.sh update <ticket> --description-file <draft> --title "[I2C1] …"`; a title starting with `[` replaces the whole title.
- `[I#C#]` = Impact 1–5 + Complexity 1–5, e.g. `[I5C1]` = high impact, easy.
- No `[N pts] **Scenario` lines here: pass `--points <N>` (1 pt = 1 day).

Examples: `Platform Table Export Emails not triggering when requested`, `[I4C4] CICD constantly runs into permissions error causing excessive retries to pass`, `[I5C5] Modernize infrastructure management so that every cloud resource is managed with Terraform`.

## Bug template (P1, P2)

Sections are numbered in investigation order but listed tests-first on purpose.

```markdown
**AND IT'S BLOCKING** {subject} {to perform X action}

## What project/product was this related to, who flagged it?

- Product/Area:
- Reporter:

## 3) Test Names Added/Adjusted for Root Cause

**Frontend**

**Backend**

**Data Validation Queries** (if applicable to show data issue)

- LOG TEST COVERAGE INCREASE (e.g. Frontend: x% -> y%)

---

## 1) Symptoms + Reproduction Confirmation

- {observed behavior — what the user/system experiences}
- {steps, links, screenshots or recording showing how to reproduce}

## 2) Approach: Root Cause + Debrief

- Introduced at: {link to the line in the PR}
- Debrief on cause of issue:

---

## References

- {documentation that would serve this issue in the future}

<details><summary>🤖 Implementation plan (for agents)</summary>

{per `implementation-plan.md`; with the root cause unknown, PR 1 adds a failing test that reproduces the bug}

</details>
```

Add `--label bug-untestable` when it can't be reproduced by an automated test, and `--label bug-unrelated-to-product-behavior` when it isn't tied to defined product behavior (PM may convert it to P3).

## Debt / Improvement template (P3, Improvement)

Give concrete reasons, not "it's messy / it's slow".

```markdown
## Where/What is the Debt or Improvement, What is the Impact

- {what slows down, becomes risky, or accumulates / what the improvement unlocks}
- {what code, pattern, or behavior is suboptimal / what improvement is needed}
- Impact: {1–5, 5 = high}

## Complexity Rationale

- {complexity of the fix; does it add/remove dependencies or maintenance?}
- Complexity: {1–5, 5 = high}

## Approach: Refinement + Improvement

- {fill when actioning implementation steps}

## References

- {citations to known adoption/impact of addressing the debt or making the improvement}

<details><summary>🤖 Implementation plan (for agents)</summary>

{per `implementation-plan.md`}

</details>
```

Source: [Development Team Jira Ticket Standards](https://citylitics.atlassian.net/wiki/spaces/DEV/pages/2070708231/Reference+Development+Team+Jira+Ticket+Standards#Ticket-Structure-&-Automation)
