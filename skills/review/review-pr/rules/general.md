---
paths: "**"
---

# General rules

Apply to every file.

## Coverage
- Flag an added or changed behaviour, or a fixed bug, that no test would catch if it broke. Fix by adding the smallest test, preferably a new case in an existing parametrized test.
- Never flag missing tests for logging, wiring, trivial code or branches the types rule out, and never ask for a test only to raise coverage.

## Comments (Strictly Enforced)
- Write code that reads like a sentence. Flag a comment that restates the check or outcome of the lines below it (`# only members own a list, so others are denied` above a guard that raises `PermissionDenied`). Fix by renaming the function, variable or error message (`member_team_id` → `team_id_if_member`), then delete the comment.
- Comment only as a last resort. Never explain *what* the code does; explain what the code can't say: reasoning, caveats, side effects.
- Remove outdated, redundant or unnecessary comments.

## Lint suppressions
- Flag every new `eslint-disable`, `@ts-ignore`, `@ts-expect-error`, `# noqa`, `# type: ignore` and similar. Fix the code the rule caught instead.
- Keep a suppression only when its rule is style-only or wrong for that line, with a comment that says why.

## Naming
- Booleans read as questions (`is_active`, `hasAccess`).
- Rename only to a word the codebase already uses for that concept. Never coin a compound (`is_admin_view`) for a value that feeds an existing parameter (`is_admin=`); keep the parameter's name. Name an overridable method by what it decides (`_shows_drafts`), not by who sees the result.
- Use one word per concept across the codebase, and never one word for two concepts.
- If something is hard to name, it's probably two things; split it.

## Functions and design
- Validate at the top (or upstream) and return early on failure.
- Prefer deep functions and modules: a small, simple interface that hides a lot of work.
- Never add pass-through methods or thin wrappers.
- Make side effects explicit; never hide them.
- Make the common case the default. Add a config option only when callers know better than you.
- If a shared helper needs a flag for each caller, rethink the boundary.
- Flag over-engineering: an abstraction built before a second caller needs it. Signs: a new shared component, hook or file with one caller; a slot or prop (`children`, a render prop, a widened `ReactNode` type) that only one caller fills, always with the same value; a new file for a few lines of layout. Propose the simpler version: keep it local to the one caller (a private component or inline code in the same file) and extract when a second caller appears. Judge by what the reader must follow: if reading the call site means opening extra files to see what renders, flag it.
- Code should be robust, but treat over-defensive code as a red flag. Unnecessary checks and guards (e.g., `if x is not None` before every use, object existence checks) can indicate design issues.
- A new `if` added to an unrelated flow is a design problem, not a nit. Move the logic into its own function, state or module.
- A refactor must cut the number of concepts a reader holds. Moving the same logic somewhere new is not simpler. Prefer the version where whole branches, modes or layers disappear.
- Keep feature logic in the module that owns it, out of shared modules.
- A silent fallback (`?? default`, `or {}`, an `except` that returns `None`) that hides an unclear invariant: make the type or boundary explicit instead.

### Code smells
Flag these as possible smells ("possible Feature Envy"), never hard violations. A repo rule that endorses the pattern wins.
- **Feature Envy**: a function that uses another object's data more than its own. Move it onto that data.
- **Data Clumps**: the same few fields or arguments that keep travelling together. Bundle them into one type.
- **Primitive Obsession**: a string or number standing in for a domain concept. Give the concept its own small type.
- **Message Chains**: long `a.b().c().d()` navigation. Hide the walk behind one method on the first object.

## General
- Keep files under 800 lines unless there's a good reason.
