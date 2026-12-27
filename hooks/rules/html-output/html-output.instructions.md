---
paths: "**/*.html"
---

# HTML Output Conventions

- **Self-contained**: inline CSS and JS, no CDN links or external assets.
- **Timestamp every write**: put `<div style="text-align:right; font-size:12px;">Generated YYYY-MM-DD HH:MM</div>` right after `<body>`. Update it on each rewrite.
- **Open after every write**: `open <path>.html`.
- **Prefer two columns** when the content splits into two halves (input/output, before/after).
