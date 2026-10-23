# Repo rules: WatrHub/watrhub-django

Apply only when the target repo is `WatrHub/watrhub-django`. These add to [code-style.md](../code-style.md).

## Backend

### Django
- Put constants and reusable strings in the app's `constants.py`, not inline.
- `full_clean()` on Django 3.2 doesn't run `CheckConstraint`s or conditional `UniqueConstraint`s. If a user can break one, also validate it in the service or `clean()` to return a `ValidationError` instead of an `IntegrityError`.

### Python
- Ruff's `TID251` already bans `typing.Any` imports, so a new `Any` usually means a `# noqa` was added.

### Tests (`app/tests/**/*.py`)
- The test path mirrors the source path under `app/tests/` (`app/user_data/pages/sidebar_layout.py` → `app/tests/user_data/pages/test_sidebar_layout.py`). Don't invent directories that aren't in the source; extra subdirectories or files after that prefix are fine, so don't flag them.

## Frontend

### React
- Use antd components before building custom ones.
- Don't deviate from the design's `font-weight` (bolding) for antd components.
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
