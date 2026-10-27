---
domain: frontend
paths: "app/frontend/**/*.{js,jsx,ts,tsx,css}"
---

# Repo rules: WatrHub/watrhub-django frontend

## React
- Use antd components before building custom ones.
- Don't deviate from the design's `font-weight` (bolding) for antd components.
- MUI is deprecated. Don't add new MUI imports; use antd. Leave existing MUI usage alone unless the PR touches it.
- Redux is deprecated. Don't add new Redux code (`connect`, thunks, sagas, slices). Leave existing Redux alone unless the PR touches it. Server data goes through Query hooks.

## JavaScript / TypeScript
- Don't use lodash on the frontend. Use native JavaScript (`Array` methods, `Object.entries`, optional chaining, `structuredClone`). Flag any new `lodash` or `lodash-es` import.

## Styling
- Use a `style.module.css` file in the component's folder for local styles, unless the styling is very simple (then inline styles are fine). Reusable CSS goes in `src/index.css`.
- Don't add new CSS-in-JS (MUI `styled`, `styled-components`). Use CSS modules instead. Exception: editing existing CSS-in-JS code, where matching the existing approach is fine.
