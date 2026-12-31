# Skill mechanics

## Who can invoke it

- **The agent and you** (default): the `description` loads on every turn, and other skills can call the skill. Write the description as a pointer, with the cases that trigger it.
- **Only you**: set `disable-model-invocation: true`. The description costs the agent nothing, but no skill can call this one, and you have to remember it exists. Write a one-line summary for people.

Let the agent invoke it only when the agent or another skill must reach it unprompted.

Put reference that two user-only skills share in a plain file that both link, because neither skill can call the other.

## When to split

Split off an agent-invoked skill when a word you use in prompts should trigger it alone, or when another skill needs it. Each split adds a description to every turn.

When you have more user-only skills than you can remember, add one user-only skill that lists the others and when to use each.
