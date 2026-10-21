---
applyTo: ".skill-only/**"
paths: ".skill-only/**"
---

# Jira Ticket Standards
- **TicketTitle** — [As an <actor> I {want to}] <TicketTitle> so that <WhyThisMatters>
- **Points** — 1 pt = 1 day of work; estimate per scenario, sum for total
- **Scenarios** — declarative and concise; include 2–3 of the 4 Ws (who/what/why/when), bullets include acceptance criteria/definition of done

## Ticket Body Template

```markdown
**SO THAT** {derive from Epic scenario in the format of <subject> can perform <action>}

## Scenarios

[N pts] **Scenario 1** — {declarative behavior w/ 2-3 of the 4 Ws (who/what/why/when)}
- {acceptance criteria / definition of done bullets}
- ...

[N pts] **Scenario 2** — ...

## Background

{expansion on epic scenarios this ticket is  addressing}

## References

- {relevant links User to tag during development}
```


## Compliance Checks

When auditing a ticket, verify:
1. Title maps to a sequence tag in the parent epic
2. Every scenario is declarative (no implementation steps)
3. Total points present and matches sum of scenario points
