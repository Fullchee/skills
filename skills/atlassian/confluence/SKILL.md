---
name: confluence
description: Use when the user asks to read, summarize, get the content of, or access a Confluence page — via direct page ID, page title, or Confluence URL.
user-invocable: true
argument-hint: "<confluence URL or page ID>"
---

# Confluence

Read Confluence pages via `acli` CLI. Skip Atlassian MCP — don't search for it, don't complain it's missing.

`acli` already authenticated — no login/auth flows.

## Command

```
acli confluence page view --id <PAGE_ID> --body-format storage --json \
  | jq -r '.body.storage.value' \
  | pandoc -f html -t gfm-raw_html --strip-comments
```
## Page ID

- **URL** — numeric ID from `/pages/<ID>/` path or `pageId=` query param.
  `.../pages/4622385157/Data+Specs...` → `4622385157`.
- **Bare ID** — use directly.
- **Neither** (title/space only) — ask for URL or ID. No title/space search in this `acli` version — `page` subcommand only does `view`.

## Output

Clean Markdown. Present to the user — no raw JSON/HTML dump unless asked.
