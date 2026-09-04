---
name: confluence
description: Use when the user asks to read, summarize, get the content of, or access a Confluence page, OR when the message contains a citylitics.atlassian.net Confluence URL (a /wiki/ path with /pages/ or /x/) — via direct page ID, page title, or Confluence URL.
user-invocable: true
argument-hint: "<confluence URL or page ID>"
---

# Confluence

Read Confluence pages via the REST v2 API. Skip Atlassian MCP and acli (Atlassian CLI) — don't search for it, don't complain it's missing.

Atlassian's Rovo MCP preview server doesn't support reading page comments (inline or footer) as of 2026-09-04. This skill exists to cover that gap.

## Auth

All reads use basic auth with an API token. Requires `ATLASSIAN_API_TOKEN` env var.

- **Not set** → tell the user: create a token at https://id.atlassian.com/manage-profile/security/api-tokens, then export `ATLASSIAN_API_TOKEN`. Stop — can't read anything without it.

IMPORTANT: run every command as ONE bash call with vars inlined in the same invocation (see below). Never split var assignment and curl into separate tool calls — a fresh shell won't have the vars, auth silently fails, and `jq` chokes on the HTML error page instead of JSON.

## Page body

```
SITE=citylitics.atlassian.net EMAIL=fullcheez@citylitics.com; \
curl -s -u "$EMAIL:$ATLASSIAN_API_TOKEN" \
  "https://$SITE/wiki/api/v2/pages/<PAGE_ID>?body-format=storage" \
  | jq -r '.body.storage.value' \
  | pandoc -f html -t gfm-raw_html --strip-comments
```

## Comments (opt-in)

Only when the user asks for comments.

```
# footer comments (swap footer-comments → inline-comments for inline)
SITE=citylitics.atlassian.net EMAIL=fullcheez@citylitics.com; \
curl -s -u "$EMAIL:$ATLASSIAN_API_TOKEN" \
  "https://$SITE/wiki/api/v2/pages/<PAGE_ID>/footer-comments?body-format=storage&limit=100" \
  | jq -r '.results[].body.storage.value' \
  | pandoc -f html -t gfm-raw_html --strip-comments
```

Fetch both `footer-comments` and `inline-comments`. Paginated — if `_links.next` present, more comments exist; follow it or note truncation to the user.

## Page ID

- **Page URL** — numeric ID from `/pages/<ID>/` path or `pageId=` query param.
  `.../pages/4622385157/Data+Specs...` → `4622385157`.
- **Tiny/share link** (`/wiki/x/<id>`, from the Share button) — no numeric ID. Resolve via redirect:
  ```
  SITE=citylitics.atlassian.net EMAIL=fullcheez@citylitics.com; \
  curl -s -o /dev/null -D - -L -u "$EMAIL:$ATLASSIAN_API_TOKEN" \
    "https://$SITE/wiki/x/<id>" | grep -i '^location:' | tail -1
  ```
  Grab the numeric ID from the `Location` header's `/pages/<ID>/`, then use the normal page-body flow.
  IMPORTANT: never combine `-L` with `%{url_effective}` while using `-u` — curl embeds the API token in the effective URL and leaks it into output. Read the `Location` header instead.
- **Bare ID** — use directly.
- **Neither** (title/space only) — ask for URL or ID. No title/space search.

## Output

Clean Markdown. Present to the user — no raw JSON/HTML dump unless asked.
