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

Use `playwright-cli`. It has a persistent profile and saved login state, and it runs without the Orca app. Do not use `agent-browser` (not installed) or Orca's embedded browser (needs Orca running, and it is for Orca-managed worktrees).

## Steps

1. **Find the component.** Take the file from the `@` reference, else search `app/frontend/app/src` for the named thing. Done when you have one component file.
2. **Walk up to a route.** Grep for who renders it, then who renders that, until a file under `src/routes/` or a `<Route path=...>` appears. Note every prop, query param, store value or click that gates it (e.g. `visible`, a selected row, a feature flag, a role).
3. **Pick the user.** Default `devops@citylitics.com` (staff, team 1). Use `market-sales-demo@citylitics.com` (team 995) when the page is customer-only: staff get 401 on feedback, and like, bullseye and Add to List are disabled for them. Pick another user only when the data or permission needs it, and name why.
4. **Fill route params with real data.** Query the local DB for ids that make the page non-empty (`docker exec -i local-dev-django-1 python manage.py shell`, run as the chosen user's team). Never invent an id. No row fits: say which data is missing.
5. **Build the URL.** Use `http://localhost:3000` plus the route and params. If a click opens the element (a modal), the URL is the page, and the click is a one-line instruction.
6. **Open it signed in.** Run `playwright-cli open http://localhost:3000/login --headed --persistent`, then `snapshot`.
   - Already past `/login` as the chosen user: `goto` the URL.
   - On the sign-in page: `fill` "Work Email Address" and "Password" (`localpassword`), click the exact "Sign In" button (not "Sign in with Microsoft"), then `goto` the URL.
   - "The email or password provided is not correct": reset it with `$SKILL_DIR/../playwright-harness/harness/reset-local-password.sh <email>`, then retry once.
   - "Too many login attempts": run `cache.delete_pattern("throttle_login_*")` in the Django shell, then retry once.
   - A different user is signed in: `cookie-clear`, then sign in as the chosen one.
7. **Trigger it and check.** Perform the clicks from step 2, `snapshot`, and confirm the element is visible. Done when the snapshot shows it. If not, say what blocks it; do not report the URL as working.
8. **Reply** with the URL first, then the user, then the click path in one line.

## Reply shape

```
http://localhost:3000/<route>
User: devops@citylitics.com
Click: <row> → <button> opens the modal
```
