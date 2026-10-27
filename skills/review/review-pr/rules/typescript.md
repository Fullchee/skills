---
domain: frontend
paths: "**/*.{js,jsx,ts,tsx,mjs,cjs}"
---

# JavaScript / TypeScript
- Many parameters (roughly four or more) is a smell: the function probably does too much, so first look at splitting it or grouping related values into one object.
- If it genuinely needs that many inputs, take a single destructured object (`function createUser({ firstName, email, isAdmin = false })`) instead of positional arguments. Call sites become self-documenting, order stops mattering and defaults are easy.
- Flag a new `as X` type assertion, especially on a partial mock (`{ path } as ReturnType<typeof useRouteMatch>`). Use a typed fixture or factory instead. Skip `as unknown as X`; ESLint covers it.
