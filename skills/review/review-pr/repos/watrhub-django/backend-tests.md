---
domain: backend
paths: "app/tests/**/*.py"
---

# Repo rules: WatrHub/watrhub-django backend tests
- The test path mirrors the source path under `app/tests/` (`app/user_data/pages/sidebar_layout.py` → `app/tests/user_data/pages/test_sidebar_layout.py`). Don't invent directories that aren't in the source; extra subdirectories or files after that prefix are fine, so don't flag them.
