---
paths: ["**/tests/**", "**/test_*.py", "**/*_test.py", "**/conftest.py", "**/*.{test,spec}.{js,jsx,ts,tsx}"]
---

# Tests

Apply strictly: look for duplicate or near-duplicate tests, tests that should be one parametrized test, and tests that add no coverage, and propose the shorter, readable version.

- Write the least test code that covers the behaviour. Fewer lines and fewer tests is the goal.
- No duplicate tests. Two tests that differ only in input or expected value become one parametrized test. Flag tests that cover the same branch or assert the same thing, including a new test that repeats one already in the module or an existing test file for the same code.
- Parametrize (`pytest.mark.parametrize`, `it.each`) as much as possible. Give each case an `id` (`pytest.param(..., id="expired_token")`) so a failure names the case.
- Parametrize on the smallest value that varies. If every case wraps the same shape (`{ user_type: "Sales User" }`), make the case the bare value (`userType: "Sales User"`) and build the object once in the test body.
- Add a case to an existing test before writing a new test. Move repeated setup into a fixture or a helper.
- Remove tests that add no coverage: they repeat another test, assert only a mock was called, or test trivial code.
- Keep each test readable: one behaviour, a name that states it, and arrange/act/assert in order. No logic (loops, `if`) in the test body. Don't parametrize so far that the test needs branching to work.
- Make failures readable: the assertion's failure message alone should say what broke. Flag a count or boolean standing in for a yes/no check, such as `queryAllBy*(...).toHaveLength(0 | 1)`, `expect(x !== null).toBe(true)` or `assert len(rows) == 0`. Use the matcher that names the intent: `toBeInTheDocument()` / `not.toBeInTheDocument()`, `assert not rows.exists()`. If parametrized cases need opposite matchers (present vs absent), split them into separate tests instead of encoding the matcher as a case value.
- Mock async tasks and everything outside the project. Never call a real third-party API.
- Don't test library, framework or other vetted third-party code; test your integration with it.
