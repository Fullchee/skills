---
applyTo: ".skill-only/**"
paths: ".skill-only/**"
---

# Bug / Incident & Debt / Improvement Jira Standards

## Jira Automation Rules

### Trigger Matrix

| Ticket Type | Jira Issuetype | Discriminator | Automation Trigger | Template Applied | Automation Actions |
|---|---|---|---|---|---|
| Bug P1 (Incident) | Bug | label `P1` or `incident-postmortem` | Issue Created, issuetype=Bug, P1 or incident-postmortem label | Bug/Incident template | summary → `[INCIDENT][P] - …`, priority → Highest, auto-assign |
| Bug P2 (default) | Bug | no `P1`/`P3` labels | Issue Created, issuetype=Bug, no P1/P3 labels | Bug/Incident template | adds label `P2`, summary → `[P] - …`, auto-assign |
| Tech Debt P3 | Bug | label = `P3` | Issue Created, issuetype=Bug, P3 label | Debt/Improvement template | labels SET to `tech-debt`+`P3` (wipes others), summary → `[I#C#][P] - …` |
| Improvement | Improvement | issuetype | Issue Created, issuetype=Improvement | Debt/Improvement template | summary → `[I#C#][] …` |

### Creation Flows

#### Bug / Incident Template

**P1 (Incident)**
1. Create Bug WITH label `P1` (or `incident-postmortem`)
2. Automation fires for Bug + P1/incident-postmortem label
3. Applies Bug/Incident template; summary → `[INCIDENT][P] - …`, priority → Highest, auto-assigns

**P2 (Bug, default)**
1. Create Bug without any particular inputs
2. Automation fires on Bug, no P1/P3 labels → adds label `P2`
3. Applies Bug/Incident template; summary → `[P] - …`, auto-assigns

#### Debt / Improvement Template

**P3 (Tech Debt)**
1. Create Bug WITH label `P3`
2. Automation fires for Bug/P3 Label
3. Applies Debt/Improvement template; summary → `[I#C#][P] - …`, labels SET to `tech-debt`+`P3`

**Improvement**
1. Create issue as issuetype=Improvement
2. Automation fires on Issue Created, issuetype=Improvement
3. Applies Debt/Improvement template; summary → `[I#C#][] …`

### Rules

1. Template at creation determined by label + issue type
2. **Label exclusivity**: Bug ticket must never carry both `P1` and `P3`

### Edge Cases

- Bug promoted to P3 after creation → No action (automation runs on creation only)
- Bug with P1 + P3 labels simultaneously → incident branch wins (first-match); Bug/Incident template applied
- P3 branch SETs labels → any other labels added at creation are wiped
- Improvement issuetype never gets Bug/Incident template

---

## Template 1 — Bug / Incident (P1 + P2)

**Title:** `[P] [feature] [describe broken in what way]`
- example: `[P] Platform Table Export Emails not triggering when requested`

```
*AND IT'S BLOCKING* [subject] [to perform X action]

h2. What project/product was this related to, who flagged it?
* Product/Area:
* Reporter:

h2. 3) Test Names Added/Adjusted for Root Cause
*Frontend*
*Backend*
*Data Validation Queries* (if applicable to show data issue)
* LOG TEST COVERAGE INCREASE (e.g Frontend: x% -> y%)

----

h2. 1) Symptoms + Reproduction Confirmation
* {log observed behavior — what the user/system experiences}
* {steps, links, screenshots or recording to show reproduction pathway}

h2. 2) Approach: Root Cause + Debrief
* Introduced at: +hyperlink to Line# in PR+
* Debrief on cause of issue (base on Line# or otherwise):

----

h2. References
* {Documentation that would serve this issue in the future?}
* <label> *bug-untestable* — cannot be reproduced via automated test; added for senior review of future test feasibility
* <label> *bug-unrelated-to-product-behavior* — no direct association to defined product behavior; for PM review to re-categorize or convert to P3
```

## Compliance Checks (Bug / Incident)

1. Priority label set (P1 / P2)
2. Product/Area + Reporter populated
3. `bug-untestable` or `bug-unrelated-to-product-behavior` applied when relevant

---

## Template 2 — Debt / Improvement

- label = P3 on a **Bug** issue type marks it as non-blocking debt. Improvement = separate Jira issue type; no P3 label needed.

**Title:**
- Debt: `[I#C#][component/behavior] — [so that|causing] [outcome]`
    - example: `[I4C4] CICD constantly runs into permissions error causing excessive retries to pass`
- Improvement: `[I#C#][Improve|Modernize|Migrate] [component/system] — so that [outcome]`
    - example: `[I5C5] Modernize infrastructure management so that every cloud resource is managed with Terraform`
- `[I#C#]` = Impact (1–5) + Complexity (1–5) ratings; visible at a glance (e.g. `[I5C1]` = high impact, easy to implement)

```
h2. Where/What is the Debt or Improvement, What is the Impact
* {what slows down, becomes risky, or accumulates / what does the improvement unlock}
* {what code, pattern, or behavior is suboptimal / what improvement is needed}
* {rate Impact from 1–5, 5 = high -> tag in ticket title}

h2. Complexity Rationale
* {complexity of fix/implementation; does it add/remove dependencies? requires extra maintenance?}
* {rate Complexity from 1–5, 5 = high -> tag in ticket title}

h2. Approach: Refinement + Improvement
* {fill when actioning implementation steps}

h2. References
* {citations to known adoption/impacts for addressing the tech debt or introducing the improvement}
```

## Compliance Checks (Debt / Improvement)

1. Describe concrete reasoning, not vague "it's messy / it's slow"
2. Impact rated 1–5
3. Complexity rated 1–5
4. Debt = P3 label on Bug issue; Improvement = Improvement issue type (no P3)


## References: Confluence
- [General Team Tickets Guidelines](https://citylitics.atlassian.net/wiki/spaces/DEV/pages/2070708231/Reference+Development+Team+Jira+Ticket+Standards#Ticket-Structure-&-Automation)
