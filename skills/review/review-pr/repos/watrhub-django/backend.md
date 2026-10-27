---
domain: backend
paths: "app/**/*.py"
exclude: ["app/tests/**", "**/migrations/**"]
---

# Repo rules: WatrHub/watrhub-django backend

## Django
- Put constants and reusable strings in the app's `constants.py`, not inline.
- `full_clean()` on Django 3.2 doesn't run `CheckConstraint`s or conditional `UniqueConstraint`s. If a user can break one, also validate it in the service or `clean()` to return a `ValidationError` instead of an `IntegrityError`.

## Python
- Ruff's `TID251` already bans `typing.Any` imports, so a new `Any` usually means a `# noqa` was added.
