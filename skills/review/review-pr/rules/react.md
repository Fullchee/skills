---
domain: frontend
paths: "**/*.{jsx,tsx}"
---

# React
- Don't overuse `useEffect`.
- Keep business and reusable logic in custom hooks.
- Use refs and state, not `querySelector` or `setTimeout` workarounds.
- Too many props is a smell: group them, pass `children` or read from context.
- If a prop passes through three or more components that don't use it, move it to context or a hook.
- Don't take a prop the component can derive itself from the router, context or a hook (such as the current URL or a query param). Pass only what the caller alone knows.
- Inline a single-use local that holds a short call or expression into the JSX prop that reads it (`breadcrumbs={buildCrumbs(a, b)}`, not `const crumbs = buildCrumbs(a, b)` above the `return`). Keep the local when it's used twice, needs a name to explain it, or the expression runs past a few lines.
