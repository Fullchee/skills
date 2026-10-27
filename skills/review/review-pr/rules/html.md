---
paths: "**/*.{html,jsx,tsx}"
---

# HTML

No domain: Django templates match too, and they belong to neither the backend nor the frontend bucket.

- Use semantic HTML elements (`button`, `nav`, `main`, `section`, `ul`/`li`, `label`, `form`, `table`, `header`/`footer`) instead of generic `div`s and `span`s when one fits. They come with accessibility roles, keyboard behavior and focus handling for free.
- Don't put `onClick` on a `div` or `span`; use a `button` (or `a` for navigation).
- Don't add `role` or `aria-*` attributes that a semantic element already provides.
