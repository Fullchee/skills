# Code style rules

Generic rules: my personal preferences. They apply to every repo. Repo-specific rules live in [repos/](repos/) and are added on top.

## Python
- Docstrings use the Google format, stay to one line, and are omitted for self-explanatory code. Add more only for a non-obvious *why*, never to restate *what* the code does.
- Type hints also go on non-obvious variable assignments.
- No new `Any` (`typing.Any`, `Any` in annotations, casts to `Any`); use the precise type (`TypedDict`, `Protocol`, a generic, `object` or a union).
- Write `X | None`, not `Optional[X]`, and drop the `Optional` import if it's now unused.
- Use keyword-only arguments (`def item_buy(*, item, user)`) when a function takes more than one argument.
- Use `django.utils.timezone` for datetime operations, `datetime.timezone.utc` for UTC and `zoneinfo` for other timezones.

## Django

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
- Call `full_clean()` before `save()`.
- Pass `update_fields` to `save()` in update services.
- Wrap a service that does multiple writes that must succeed or fail together in `@transaction.atomic`.
- Run side effects that must only happen after a successful write (emails, queued jobs) in `transaction.on_commit()`.

### General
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

## Tests
- Write the least test code that covers the behaviour. Fewer lines and fewer tests is the goal.
- Require 100% test coverage of added and changed lines. Flag any new branch, function or component that no test runs (`pytest --cov` or `vitest --coverage` shows it). Fix by adding the smallest test, preferably a new case in an existing parametrized test.
- No duplicate tests. Two tests that differ only in input or expected value become one parametrized test. Flag tests that cover the same branch or assert the same thing, including a new test that repeats one already in the module or an existing test file for the same code.
- Parametrize (`pytest.mark.parametrize`, `it.each`) as much as possible. Give each case an `id` (`pytest.param(..., id="expired_token")`) so a failure names the case.
- Parametrize on the smallest value that varies. If every case wraps the same shape (`{ user_type: "Sales User" }`), make the case the bare value (`userType: "Sales User"`) and build the object once in the test body.
- Add a case to an existing test before writing a new test. Move repeated setup into a fixture or a helper.
- Remove tests that add no coverage: they repeat another test, assert only a mock was called, or test trivial code.
- Keep each test readable: one behaviour, a name that states it, and arrange/act/assert in order. No logic (loops, `if`) in the test body. Don't parametrize so far that the test needs branching to work.
- Mock async tasks and everything outside the project. Never call a real third-party API.
- Don't test library, framework or other vetted third-party code; test your integration with it.
- Search `conftest.py` files and the test module for an existing fixture before writing setup. Flag new tests that build objects inline (`User.objects.create(...)`, a factory call) that a fixture already provides; use the fixture. Add a new fixture only when its setup will be reused.
- Mark the module with `pytestmark = pytest.mark.django_db`, not per-test decorators.
- Group tests in classes (`class TestOwnerList:`) with `endpoint` or `view_name` as class attributes.
- Resolve URLs with `reverse()`, never hardcoded paths.

## React
- Prefer smaller and focused components. Split a component that does too many things.
- Don't overuse `useEffect`.
- Keep business and reusable logic in custom hooks.
- Use refs and state, not `querySelector` or `setTimeout` workarounds.
- Too many props is a smell: group them, pass `children` or read from context.
- If a prop passes through three or more components that don't use it, move it to context or a hook.
- Don't take a prop the component can derive itself from the router, context or a hook (such as the current URL or a query param). Pass only what the caller alone knows.

## JavaScript / TypeScript
- Many parameters (roughly four or more) is a smell: the function probably does too much, so first look at splitting it or grouping related values into one object.
- If it genuinely needs that many inputs, take a single destructured object (`function createUser({ firstName, email, isAdmin = false })`) instead of positional arguments. Call sites become self-documenting, order stops mattering and defaults are easy.
- Flag a new `as X` type assertion, especially on a partial mock (`{ path } as ReturnType<typeof useRouteMatch>`). Use a typed fixture or factory instead. Skip `as unknown as X`; ESLint covers it.

## Dependencies
- Don't add a version override, resolution or pin (`overrides`, `resolutions`, `pnpm.overrides`, exact-version pins) unless you show it is needed. Remove it, re-resolve the lockfile, and confirm the conflict still appears. Flag an override whose comment names a cause (such as "X pulls in Y@18") that the lockfile does not show.

## antd
- Flag new uses of APIs that antd v4 or v5 removed, or that v6 deprecates (removed in v7). Use the replacement. Flag only new or changed lines.
- If a deprecated API is unavoidable, require a comment that says why.
- Removed in v5:
  - `PageHeader` (including `extra`): use a plain header (`Flex`, `Typography.Title`, `Space`) or `PageHeader` from `@ant-design/pro-components`.
  - `Comment`: use `@ant-design/compatible` or build it.
  - `Tag` `visible`: render the `Tag` conditionally.
  - `LocaleProvider`: use `ConfigProvider` `locale`.
  - `message.warn`: use `message.warning`.
  - `moment` in `DatePicker` and `Calendar`: use `dayjs`.
  - Less variables and `modifyVars`: use `ConfigProvider` `theme.token`.
- Open state: `visible` / `onVisibleChange` / `afterVisibleChange` on `Modal`, `Drawer`, `Tooltip`, `Popover`, `Dropdown`, `Image`: use `open` / `onOpenChange` / `afterOpenChange`. For `Select`-like components use `onOpenChange` instead of `onDropdownVisibleChange`.
- Children-as-config: use `items` / `options` instead of `Menu.Item`, `Tabs.TabPane`, `Collapse.Panel`, `Steps.Step`, `Breadcrumb.Item`, `Timeline.Item`, `Mentions.Option`, `Anchor` / `Descriptions` / `Menu` children, `AutoComplete` `dataSource`.
- Compact groups: use `Space.Compact` instead of `Input.Group`, `Button.Group`, `Dropdown.Button`, and `InputNumber` `addonBefore` / `addonAfter`.
- `BackTop`: use `FloatButton.BackTop`. `Statistic.Countdown`: use `Statistic.Timer type="countdown"`.
- Popup and style props: use `classNames` / `styles` instead of one-off props.
  - `dropdownClassName` / `popupClassName` / `dropdownStyle` / `popupStyle` on `Select`, `AutoComplete`, `Cascader`, `TreeSelect`, `DatePicker`: use `classNames.popup.root` / `styles.popup.root`.
  - `dropdownRender`: use `popupRender`. `dropdownMatchSelectWidth`: use `popupMatchSelectWidth`.
  - `bodyStyle`, `headStyle`, `maskStyle`, `headerStyle`, `labelStyle`, `valueStyle`, `imageStyle` and similar on `Modal`, `Drawer`, `Card`, `Descriptions`, `Statistic`, `Empty`: use `styles.body`, `styles.header`, `styles.mask` and so on.
  - `Tooltip` / `Dropdown` `overlayClassName` / `overlayStyle`: use `classNames.root` / `styles.root`.
  - `Dropdown` `overlay`: use `menu={{ items }}`.
- `bordered` on `Card`, `Input`, `InputNumber`, `Select`, `Cascader`, `TreeSelect`, `DatePicker`, `Tag`: use `variant`.
- Renamed `position` / `direction` props: `Space` / `Space.Compact` / `Steps` / `Splitter` `direction` or `layout` become `orientation`. `Tabs` `tabPosition` becomes `tabPlacement`. `Button` `iconPosition` becomes `iconPlacement`. `Collapse` `expandIconPosition` becomes `expandIconPlacement`. `Carousel` `dotPosition` becomes `dotPlacement`. `Table` `pagination.position` becomes `pagination.placement`. `Space` `split` becomes `separator`.
- `destroyOnClose`, `destroyInactivePanel`, `destroyInactiveTabPane`, `destroyPopupOnHide`, `destroyTooltipOnHide`: use `destroyOnHidden`.
- `Modal` / `Drawer` `maskClosable`: use `mask.closable`. `Drawer` `width` / `height`: use `size`.
- `Alert` and `Notification` `message`: use `title`. `Alert` `closeText`: use `closable`. `Notification` `btn`: use `actions`.
- `Slider` `tooltipVisible`, `tipFormatter`, `onAfterChange`: use `tooltip.open`, `tooltip.formatter`, `onChangeComplete`.
- `Table` `filterDropdownOpen` / `onFilterDropdownOpenChange`: use `filterDropdownProps.open` / `filterDropdownProps.onOpenChange`.
- `size="default"` on `Avatar`, `Badge`, `Spin`, `Steps`: use `size="medium"`.
- Prefer `App.useApp()` (or `useNotification`) over static `message`, `notification` and `Modal.confirm` calls, so they follow the theme and context.

## HTML
- Use semantic HTML elements (`button`, `nav`, `main`, `section`, `ul`/`li`, `label`, `form`, `table`, `header`/`footer`) instead of generic `div`s and `span`s when one fits. They come with accessibility roles, keyboard behavior and focus handling for free.
- Don't put `onClick` on a `div` or `span`; use a `button` (or `a` for navigation).
- Don't add `role` or `aria-*` attributes that a semantic element already provides.

## Styling
- Build toward a design system: keep style constants in one place and reuse them.
- Prefer native nested CSS over repeating parent selectors.

## Comments (Strictly Enforced)
- Write code that reads like a sentence. Choose clear names and structure over explaining the code in a comment.
- Comment only as a last resort. Never explain *what* the code does; explain what the code can't say: reasoning, caveats, side effects.
- Remove outdated, redundant or unnecessary comments.

## Lint suppressions
- Flag every new `eslint-disable`, `@ts-ignore`, `@ts-expect-error`, `# noqa`, `# type: ignore` and similar. Fix the code the rule caught instead.
- Keep a suppression only when its rule is style-only or wrong for that line, with a comment that says why.

## Naming
- Booleans read as questions (`is_active`, `hasAccess`).
- Use one word per concept across the codebase, and never one word for two concepts.
- If something is hard to name, it's probably two things; split it.

## Functions and design
- Validate at the top (or upstream) and return early on failure.
- Prefer deep functions and modules: a small, simple interface that hides a lot of work.
- Never add pass-through methods or thin wrappers.
- Make side effects explicit; never hide them.
- Make the common case the default. Add a config option only when callers know better than you.
- If a shared helper needs a flag for each caller, rethink the boundary.
- Flag over-engineering: an abstraction built before a second caller needs it. Signs: a new shared component, hook or file with one caller; a slot or prop (`children`, a render prop, a widened `ReactNode` type) that only one caller fills, always with the same value; a new file for a few lines of layout. Propose the simpler version: keep it local to the one caller (a private component or inline code in the same file) and extract when a second caller appears. Judge by what the reader must follow: if reading the call site means opening extra files to see what renders, flag it.
- Code should be robust, but treat over-defensive code as a red flag. Unnecessary checks and guards (e.g., `if x is not None` before every use, object existence checks) can indicate design issues.
- A new `if` added to an unrelated flow is a design problem, not a nit. Move the logic into its own function, state or module.
- The same `if` or `switch` on the same value at several sites means a missing map or dispatcher. Replace them with one that every site shares.
- A refactor must cut the number of concepts a reader holds. Moving the same logic somewhere new is not simpler. Prefer the version where whole branches, modes or layers disappear.
- Reuse the existing helper instead of writing a near-copy. Keep feature logic in the module that owns it, out of shared modules.
- A silent fallback (`?? default`, `or {}`, an `except` that returns `None`) that hides an unclear invariant: make the type or boundary explicit instead.
- A new API that keeps the old one alive: move every caller in the same PR and delete the old path, unless outside consumers still need it.
- Delete code the change leaves unused: functions, components, constants, imports.

### Code smells
Flag these as possible smells ("possible Feature Envy"), never hard violations. A repo rule that endorses the pattern wins.
- **Feature Envy**: a function that uses another object's data more than its own. Move it onto that data.
- **Data Clumps**: the same few fields or arguments that keep travelling together. Bundle them into one type.
- **Primitive Obsession**: a string or number standing in for a domain concept. Give the concept its own small type.
- **Shotgun Surgery**: one logical change that forces edits across many files. Gather what changes together into one module.
- **Message Chains**: long `a.b().c().d()` navigation. Hide the walk behind one method on the first object.

## General
- Keep files under 800 lines unless there's a good reason.
- Properly scan and look for a shorter, clearer way to write the same logic, better names, improved code structure and overall keeping the codebase readable, clean and maintainable.
