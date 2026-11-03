---
domain: backend
paths: ["**/tests/**/*.py", "**/test_*.py", "**/*_test.py", "**/conftest.py"]
---

# pytest
- Search `conftest.py` files and the test module for an existing fixture before writing setup. Flag new tests that build objects inline (`User.objects.create(...)`, a factory call) that a fixture already provides; use the fixture. Add a new fixture only when its setup will be reused.
- Mark the module with `pytestmark = pytest.mark.django_db`, not per-test decorators.
- Group tests in classes (`class TestOwnerList:`) with `endpoint` or `view_name` as class attributes.
- Resolve URLs with `reverse()`, never hardcoded paths.
- Flag a `SimpleNamespace` (or ad-hoc stub class) added only to satisfy mypy or typing. Pass the real object, a `MagicMock`, or a `cast`-free fixture the code already provides; keep a stub only when the test needs its behavior.
