# Repo rules: WatrHub/watrhub-django

Apply only when the target repo is `WatrHub/watrhub-django`. These add to [code-style.md](../code-style.md).

## Backend

### Views
- Keep business logic out of views. A view orchestrates: validate input, call services, return the response.
- Validate and sanitize request data first, before any business logic, and return an error response immediately on failure.
- Parse input and build output with serializers or dataclasses.
- Document every endpoint with `@extend_schema`: examples, response codes and error cases. If the docs grow large, move them to a separate file.
- Don't wrap a view in a generic `try/except`. Django and the monitoring tool already handle unexpected errors, and a catch-all can swallow them.
- Prefer class-based views that inherit from `APIView` or `GenericAPIView` over function-based views.
- Avoid `ModelViewSet` and generic views whose `perform_create` or `serializer.save()` holds the logic; it pushes business logic into serializers.
- Use a separate input and output serializer for each API. Don't share a serializer between endpoints; a change for one silently changes the others.

### Services
- Business logic lives in services.
- Group related operations as methods on one service class.
- Keep services as independent of each other as practical; some coupling is fine.
- Keep services free of HTTP concerns (requests, responses, status codes) and independent of the runtime environment.
- Don't swallow errors in a service unless a specific constraint requires it.
- Raise domain exceptions (Django `ValidationError` or a project exception), never `rest_framework.exceptions`.
- Use keyword-only arguments (`def item_buy(*, item, user)`) when a service takes more than one argument.
- Call `full_clean()` before `save()`. On Django 3.2 it doesn't run `CheckConstraint`s or conditional `UniqueConstraint`s, so if a user can break one, also validate it in the service or `clean()` to return a `ValidationError` instead of an `IntegrityError`.
- Pass `update_fields` to `save()` in update services.
- Wrap a service that does multiple writes that must succeed or fail together in `@transaction.atomic`.
- Run side effects that must only happen after a successful write (emails, queued jobs) in `transaction.on_commit()`.

### Django
- Put constants and reusable strings in the app's `constants.py`, not inline.
- Check every query path for N+1 queries.
- Never make an HTTP call inside a database transaction; defer it with `transaction.on_commit()`.
- Short, reusable queries may live on the model class (queries, not business rules).
- Use signals only for decoupling. Always pass a `sender`, and never run queries or HTTP calls in a handler.
- Business logic never lives in views/APIs, serializers, forms, form tags, model `save()`, custom managers/querysets or signals.
- When a database constraint (`CheckConstraint`, `UniqueConstraint`) can express a validation, use it.
- No queries or saves inside loops; use `bulk_create`, `bulk_update` or `in_bulk`.

### Models
- Keep `clean()` to simple validation across non-relational fields. Validation that spans relations or needs extra queries goes in the service.
- Keep `@property` to simple values derived from the model's own fields. If it spans relations or can cause N+1 queries when serialized, move it to a service.
- When setting one field must always update another, do both in a model method (`token.set_new_secret()`).

### Python
- Use `django.utils.timezone` for datetime operations, `datetime.timezone.utc` for UTC and `zoneinfo` for other timezones.
- Ruff's `TID251` already bans `typing.Any` imports, so a new `Any` usually means a `# noqa` was added.

### Tests (`app/tests/**/*.py`)
- The test path mirrors the source path under `app/tests/` (`app/user_data/pages/sidebar_layout.py` → `app/tests/user_data/pages/test_sidebar_layout.py`). Don't invent directories that aren't in the source; extra subdirectories or files after that prefix are fine, so don't flag them.
- Mark the module with `pytestmark = pytest.mark.django_db`, not per-test decorators.
- Group tests in classes (`class TestOwnerList:`) with `endpoint` or `view_name` as class attributes.
- Resolve URLs with `reverse()`, never hardcoded paths.

## Frontend

### React
- Keep business and reusable logic in custom hooks, the way the backend keeps it in services.
- Use antd components before building custom ones.
- MUI is deprecated. Don't add new MUI imports; use antd. Leave existing MUI usage alone unless the PR touches it.
- Redux is deprecated. Don't add new Redux code (`connect`, thunks, sagas, slices). Leave existing Redux alone unless the PR touches it. Server data goes through Query hooks.

### JavaScript / TypeScript
- Don't use lodash on the frontend. Use native JavaScript (`Array` methods, `Object.entries`, optional chaining, `structuredClone`). Flag any new `lodash` or `lodash-es` import.

### React Query (`**/reactQuery/**/*.{ts,tsx}`)
- Query functions use the `nautilus*Request` helpers from `src/network/index.ts`.
- Use the key factories in `src/reactQuery/keys.tsx`, never inline key arrays.
- Type hooks with types from the generated `./apiTypes` (never edit it). If no matching type exists, flag it rather than defining one inline.

### Styling
- Use a `style.module.css` file in the component's folder for local styles, unless the styling is very simple (then inline styles are fine). Reusable CSS goes in `src/index.css`.
- Don't add new CSS-in-JS (MUI `styled`, `styled-components`). Use CSS modules instead. Exception: editing existing CSS-in-JS code, where matching the existing approach is fine.
