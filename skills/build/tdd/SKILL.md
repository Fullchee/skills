---
name: tdd
description: Test-driven development. Use when the user wants to build features or fix bugs test-first, mentions "red-green-refactor", or wants integration tests.
---

# Test-Driven Development

If `GLOSSARY.md` exists, read it so test names use the project's domain words.

## Rules of the loop

- **One slice at a time.** One seam, one failing test, one minimal implementation per cycle. Never write a batch of tests first.
- **Refactoring is not part of the loop.** It belongs to the review stage, not the red → green cycle.
- **Pick seams before the first test.** List the public interfaces under test, each with a one-line note on what it catches and misses. If a person is present, ask them to confirm the seams. In a headless run, state the seams and go on.
- When the interface's shape is in question, call the Skill tool with `codebase-design` for the seam and depth vocabulary.

## Anti-patterns a model writes by default

- **Tautological**: the expected value is recomputed the way the code computes it, so the test passes by construction. `expect(total(items)).toBe(items.reduce(...))` is wrong. `expect(total([{ price: 10 }, { price: 5 }])).toBe(15)` is right. Take expected values from a known literal, a worked example or the spec.
- **Examples only**: a parser, a calculation or a round trip has more inputs than a few examples cover. When you can state a rule that holds for every input, such as `parse(format(x)) == x`, also write a property-based test, which checks that rule against many generated inputs. Use the property-testing library that the repo already has. With none, loop over inputs from a seeded random generator, and add no dependency.
- **Mock drift**: a boundary mock returns, raises or writes something that the real dependency never does. Take the mock's behaviour from a recorded response, the dependency's docs or types, or a contract test.
