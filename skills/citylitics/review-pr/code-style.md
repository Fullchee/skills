# Code style rules

Code style rules for new and changed code. Reviews cite the rule ID (e.g. `VIEW-2`).

## Backend

### Views
- `VIEW-1` Keep business logic out of views. A view orchestrates: validate input, call services, return the response.
- `VIEW-2` Validate and sanitize request data first, before any business logic, and return an error response immediately on failure.
- `VIEW-3` Parse input and build output with serializers or dataclasses.
- `VIEW-4` Document every endpoint with `@extend_schema`: examples, response codes and error cases. If the docs grow large, move them to a separate file.
- `VIEW-5` Don't wrap a view in a generic `try/except`. Django and the monitoring tool already handle unexpected errors, and a catch-all can swallow them.
- `VIEW-6` Prefer built-in, class-based views over function-based views.

### Services
- `SVC-1` Business logic lives in services.
- `SVC-2` Group related operations as methods on one service class.
- `SVC-3` Keep services as independent of each other as practical; some coupling is fine.
- `SVC-4` Keep services free of HTTP concerns (requests, responses, status codes) and independent of the runtime environment.
- `SVC-5` Don't swallow errors in a service unless a specific constraint requires it.

### Django
- `DJ-1` Put constants and reusable strings in the app's `constants.py`, not inline.
- `DJ-2` Check every query path for N+1 queries.
- `DJ-3` Never make an HTTP call inside a database transaction.
- `DJ-4` Short, reusable queries may live on the model class (queries, not business rules).
- `DJ-5` Use signals only for decoupling. Always pass a `sender`, and never run queries or HTTP calls in a handler.
- `DJ-6` Business logic never lives in views/APIs, serializers, forms, form tags, model `save()`, custom managers/querysets or signals.
- `DJ-7` When a database constraint (`CheckConstraint`, `UniqueConstraint`) can express a validation, use it.
- `DJ-8` No queries or saves inside loops; use `bulk_create`, `bulk_update` or `in_bulk`.

### Python
- `PY-1` Use `django.utils.timezone` for datetime operations, `datetime.timezone.utc` for UTC and `zoneinfo` for other timezones.
- `PY-2` Docstrings use the Google format, stay to one line, and are omitted for self-explanatory code. Add more only for a non-obvious *why*, never to restate *what* the code does.
- `PY-3` Type hints also go on non-obvious variable assignments.

### Tests
- `TEST-1` Write few, focused tests. Duplicate, redundant or unnecessary tests are a red flag.
- `TEST-2` Backend: reuse existing fixtures; add a new fixture when its setup will be reused.
- `TEST-3` Parametrize (`pytest.mark.parametrize`, `it.each`) as much as possible.
- `TEST-4` Mock async tasks and everything outside the project. Never call a real third-party API.
- `TEST-5` Don't test library, framework or other vetted third-party code; test your integration with it.

#### Backend tests (`app/tests/**/*.py`)
- `TEST-6` The test path mirrors the source path under `app/tests/` (`app/user_data/pages/sidebar_layout.py` → `app/tests/user_data/pages/test_sidebar_layout.py`). Don't invent directories that aren't in the source; extra subdirectories or files after that prefix are fine, so don't flag them.
- `TEST-7` Mark the module with `pytestmark = pytest.mark.django_db`, not per-test decorators.
- `TEST-8` Group tests in classes (`class TestOwnerList:`) with `endpoint` or `view_name` as class attributes.
- `TEST-9` Resolve URLs with `reverse()`, never hardcoded paths.

## Frontend

### React
- `FE-1` Smaller and focussed components are preferred. Split a component that does too many things.
- `FE-2` Follow [atomic design](https://citylitics.atlassian.net/wiki/spaces/DEV/pages/2450554881/Atomic+Design+for+Components+Management) where it fits (not a hard rule), without cluttering the global directories.
- `FE-4` Follow the existing patterns for hooks and HTTP calls (see `src/reactQuery/hooks/useOwners.tsx` and the `RQ-*` rules).
- `FE-5` Don't overuse `useEffect`.
- `FE-6` Keep business and reusable logic in custom hooks, the way the backend keeps it in services.
- `FE-7` Use refs and state, not `querySelector` or `setTimeout` workarounds.
- `FE-8` Eight or more props is a smell: group them, pass `children` or read from context.
- `FE-9` If a prop passes through three or more components that don't use it, move it to context or a hook.
- `FE-10` Use antd or MUI components before building custom ones.
- `FE-11` Server data goes through Query hooks only. Don't add Redux `connect`, thunks or sagas.

### React Query (`**/reactQuery/**/*.{ts,tsx}`)
- `RQ-1` Query functions use the `nautilus*Request` helpers from `src/network/index.ts`.
- `RQ-2` Use the key factories in `src/reactQuery/keys.tsx`, never inline key arrays.
- `RQ-3` Type hooks with types from the generated `./apiTypes` (never edit it). If no matching type exists, flag it rather than defining one inline.

### Styling
- `CSS-1` Build toward a design system: keep style constants in one place and reuse them.
- `CSS-2` Style in this order of preference:
  1. A `style.module.css` file in the component's folder for local styles; reusable CSS goes in `src/index.css`.
  2. MUI `makeStyles`.
  3. Inline styles.

## Comments (Strictly Enforced)
- `CMT-1` Write code that reads like a sentence. Choose clear names and structure over explaining the code in a comment.
- `CMT-2` Comment only as a last resort. Never explain *what* the code does; explain what the code can't say: reasoning, caveats, side effects.
- `CMT-3` Remove outdated, redundant or unnecessary comments.

## Naming
- `NAME-1` Booleans read as questions (`is_active`, `hasAccess`).
- `NAME-2` Use one word per concept across the codebase, and never one word for two concepts.
- `NAME-3` If something is hard to name, it's probably two things; split it.

## Functions and design
- `FN-2` Validate at the top (or upstream) and return early on failure.
- `FN-3` Prefer deep functions and modules: a small, simple interface that hides a lot of work.
- `FN-4` Never add pass-through methods or thin wrappers.
- `FN-5` Make side effects explicit; never hide them.
- `FN-6` Make the common case the default. Add a config option only when callers know better than you.
- `FN-7` If a shared helper needs a flag for each caller, rethink the boundary.
- `FN-8` Code should be robust, but treat over-defensive code as a red flag. Unnecessary checks and guards (e.g., `if x is not None` before every use, object existence checks) can indicate design issues.

## General
- `GEN-1` Keep files under 800 lines unless there's a good reason.
- `GEN-2` Properly scan and look for a shorter, clearer way to write the same logic, better names, improved code structure and overall keeping the codebase readable, clean and maintainable.
