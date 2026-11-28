---
name: url
description: Give the localhost:3000 URL where a UI element (modal, button, table, page) is visible, and open it in a browser signed in as a local user. Use when asked where to see a component, modal, or feature in the running app.
user-invocable: true
disable-model-invocation: true
argument-hint: "<what to see, e.g. the modal in @AssignIPLResultsModal.tsx#L32>"
metadata:
  scope: repo
---

# url

Find the page that shows what the user asked for, print its `http://localhost:3000/...` URL, and open it signed in. Needs the local stack up (`curl -s -o /dev/null -w "%{http_code}" localhost:3000` prints `200`). Down: say so and stop.

Usage: `/url <what to see>`. The argument is prose, often with an `@file#Lnn` reference to a component.

## Browser tool

Use `playwright-cli`. It has a persistent profile and saved login state, and it runs without the Orca app. Do not use `agent-browser` (no saved login for the local app) or Orca's embedded browser (needs Orca running, and it is for Orca-managed worktrees).

## Steps

1. **Find the component.** Take the file from the `@` reference, else search `app/frontend/app/src` for the named thing. Done when you have one component file.
2. **Walk up to a route.** Grep for who renders it, then who renders that, until a file under `src/routes/` or a `<Route path=...>` appears. When the component is under `app/frontend/app/src`, read [`reference/ui.md`](../playwright-harness/reference/ui.md) first. Note every prop, query param, store value or click that gates it (e.g. `visible`, a selected row, a feature flag, a role).
3. **Pick the user.** Take `USERS` from the [harness table](../playwright-harness/SKILL.md#harness-supportts): `staff` by default, `user` for customer-only pages. Pick another real-data user only when the page needs it, and name why.
4. **Fill route params with real data.** Query the local DB for ids that make the page non-empty (`docker exec -i local-dev-django-1 python manage.py shell`, run as the chosen user's team). Never invent an id. No row fits: say which data is missing.
5. **Build the URL.** Use `http://localhost:3000` plus the route and params. If a click opens the element (a modal), the URL is the page, and the click is a one-line instruction.
6. **Open it signed in.** Run `playwright-cli open http://localhost:3000/login --headed --persistent`, then `snapshot`.
   - Signed in as the chosen user: `goto` the URL.
   - Otherwise: `cookie-clear`, then repeat `loginThroughUi` in [`support.ts`](../playwright-harness/harness/support.ts) by hand, including its wrong-password and throttle recovery. Never log in through the API (see [Gotchas](../playwright-harness/SKILL.md#gotchas)).
7. **Trigger it and check.** Perform the clicks from step 2, `snapshot`, and confirm the element is visible. Done when the snapshot shows it. If not, say what blocks it; do not report the URL as working.
8. **Reply** with the URL first, then the user, then the click path in one line.

## Reply shape

```
http://localhost:3000/<route>
User: devops@citylitics.com
Click: <row> → <button> opens the modal
```
