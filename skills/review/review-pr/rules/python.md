---
domain: backend
paths: "**/*.py"
---

# Python
- Docstrings use the Google format, stay to one line, and are omitted for self-explanatory code. Add more only for a non-obvious *why*, never to restate *what* the code does.
- Type hints also go on non-obvious variable assignments.
- No new `Any` (`typing.Any`, `Any` in annotations, casts to `Any`); use the precise type (`TypedDict`, `Protocol`, a generic, `object` or a union).
- Write `X | None`, not `Optional[X]`, and drop the `Optional` import if it's now unused.
- Use keyword-only arguments (`def item_buy(*, item, user)`) when a function takes more than one argument.
