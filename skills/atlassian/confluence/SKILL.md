---
name: confluence
description: Use when the user asks to read, summarize, get the content of, or access a Confluence page — via direct page ID, page title, or Confluence URL.
user-invocable: true
argument-hint: "<confluence URL or page ID>"
---

# Confluence

Read Confluence pages via `acli` CLI. Skip Atlassian MCP — don't search for it, don't complain it's missing.

`acli` already authenticated (OAuth, auto-refreshed) — no login/auth flows.

## Page body

```
acli confluence page view --id <PAGE_ID> --body-format storage --json \
  | jq -r '.body.storage.value' \
  | pandoc -f html -t gfm-raw_html --strip-comments
```

## Comments (opt-in)

`acli` can't read comments — `page` subcommand only does `view`, no comment flag. Use REST v2 for comments. Only when the user asks for comments.

REST needs an API token (acli's OAuth token isn't reusable for basic auth). Requires `ATLASSIAN_API_TOKEN` env var.

- **Not set** → tell the user: create a token at https://id.atlassian.com/manage-profile/security/api-tokens, then export `ATLASSIAN_API_TOKEN`. Stop — don't fetch comments.
- **Set** → run:

```
EMAIL=$(grep -m1 'email:' ~/.config/acli/confluence_config.yaml | awk '{print $NF}')
SITE=$(grep -m1 'site:' ~/.config/acli/confluence_config.yaml | awk '{print $NF}')

# footer comments (swap footer-comments → inline-comments for inline)
curl -s -u "$EMAIL:$ATLASSIAN_API_TOKEN" \
  "https://$SITE/wiki/api/v2/pages/<PAGE_ID>/footer-comments?body-format=storage&limit=100" \
  | jq -r '.results[].body.storage.value' \
  | pandoc -f html -t gfm-raw_html --strip-comments
```

Fetch both `footer-comments` and `inline-comments`. Paginated — if `_links.next` present, more comments exist; follow it or note truncation to the user.

## Page ID

- **URL** — numeric ID from `/pages/<ID>/` path or `pageId=` query param.
  `.../pages/4622385157/Data+Specs...` → `4622385157`.
- **Bare ID** — use directly.
- **Neither** (title/space only) — ask for URL or ID. No title/space search in this `acli` version — `page` subcommand only does `view`.

## Output

Clean Markdown. Present to the user — no raw JSON/HTML dump unless asked.
