# Backend test conventions

Applies to files under `app/tests/**/*.py`.

- **Test file location**: The test path must start with the source's directory path under `app/tests/`. Never invent directory names that aren't in source, but extra subdirectories or files may be added after that prefix (e.g. `app/tests/target_reports/sources/test_url_titles.py`). Don't flag extra paths after the prefix.
  - `app/target_reports/features/research_copilot/services.py` → `app/tests/target_reports/features/research_copilot/test_services.py`
  - `app/user_data/pages/sidebar_layout.py` → `app/tests/user_data/pages/test_sidebar_layout.py`
- Use `pytest` and `pytest-django`.
- **pytest config**: `app/pytest.ini` (`--reuse-db`, discovers `tests.py`, `test_*.py`, `*_tests.py`).
- **Settings**: `DJANGO_SETTINGS_MODULE=watrhub.settings.ci` (`IN_TESTING=True`, SQLite, LocMemCache).

## Fixtures

- Auto-discovered from `app/tests/fixtures/`. See `app/tests/conftest.py`.
- **Factory pattern**: `make_*` fixtures return factory functions with optional overrides (e.g., `make_team`, `make_user`, `make_product`). Parameters default to `Faker`-generated values.
- **Pre-built entities**: `superuser`, `dev_user`, `external_user`, `watrhub_team`. See `app/tests/fixtures/user_fixtures.py`.
- **Client fixtures**: `api_client`, `dev_user_client`, `external_user_client`, `make_api_client` (factory). All use `force_authenticate()`. See `app/tests/fixtures/client_fixtures.py`.
- **Faker**: use the `fake` fixture for generated data.

## Test style

- **Module-level mark**: `pytestmark = pytest.mark.django_db` (not per-test decorators).
- **Class-based grouping**: `class TestOwnerList:` with `endpoint` or `view_name` as class attributes.
- **URL resolution**: `reverse()` for URLs, never hardcoded paths.
- **Assertions**: `response.json()` for response data, assert on specific fields.
- **Mocking**: use `mocker` fixture from `pytest-mock`.
  - **No real network calls**: mock all third-party HTTP/network requests

```python
pytestmark = pytest.mark.django_db

class TestOwnerList:
    endpoint = reverse("owner-list")

    def test_authenticated_user_can_list_owners(self, dev_user_client):
        response = dev_user_client.get(self.endpoint)
        assert response.status_code == 200
```
