---
name: artifact
description: Write a page (report, explainer, chart, diagram, small tool) as an MDX doc in the current repo's docs/artifacts/, which agents can read later, and publish it to GitHub Pages (public repo) or a private Cloudflare site (private repo), instead of claude.ai. Use when the user asks for an artifact or shareable page, or wants to edit or republish one.
argument-hint: "[what the page should show]"
---

# artifact

An **artifact** is one MDX file in the current repo's `docs/artifacts/`. Agents read the file as a doc; people read the page built from it. This skill holds the only copy of the site's code, in `renderer/`.

`$SKILL_DIR` is this skill's base directory. Run every command from inside the repo that owns the page.

## 1. Find the host

```bash
python3 $SKILL_DIR/scripts/artifact.py where
```

It prints the repo, its host and its URL. The repo's GitHub visibility picks the host: public goes to GitHub Pages, anything else goes to a Cloudflare Worker behind a login.

On `HOST=github-pages`, everyone on the internet can read both the page and its source. Before you write personal, work or customer data there, name that data and get the user's yes.

## 2. Write the page

Create `docs/artifacts/<slug>.mdx`. To change a page, edit its file: the URL stays the same.

```mdx
---
title: Sleep in March
description: Bedtime drifted by 40 minutes, mostly on weekends.
date: 2026-03-31
---

<Callout>Weekend bedtimes explain most of the drift.</Callout>

<Chart
  label="Hours slept per week"
  data={[{ week: "1", hours: 7.5 }, { week: "2", hours: 6.9 }]}
  x="week"
  series={["hours"]}
/>
```

- **Readable as a doc**: an agent reads the source, not the page. Keep the text and numbers in the MDX, and state each chart's conclusion in prose.
- **Title**: the page shows `title` and `description` from the frontmatter, so start the body at `##`.
- **Built in**: `Callout` and `Chart` (`kind="line"` or `"bar"`) need no import.
- **State and events**: MDX holds no component state. Put an interactive part in `docs/artifacts/<Name>.tsx`, import it with `import Name from "./Name.tsx"`, and render it with `client:visible`, or `client:load` when it is the first thing on screen. It can import only `react` and `recharts`.
- **Shared components**: when a second repo needs a component, move it to `renderer/src/components/` in the skills repo and add it to `components` in `renderer/src/pages/a/[...slug].astro`.
- **Literal `{` and `<`**: escape them in prose (`\{`, `\<`) or put them in backticks; MDX reads them as code.
- **Existing HTML file**: put a self-contained page at `docs/artifacts/<slug>.html`. It publishes at the same URL and skips the layout.

## 3. Check it

Run this in the background, open `/a/<slug>` on the address it prints, and look at the page at desktop and phone widths, in light and dark. It follows edits.

```bash
python3 $SKILL_DIR/scripts/artifact.py preview
```

The page is ready when no error prints and every chart and control works. Stop the preview.

## 4. Publish

Commit the page, then:

```bash
python3 $SKILL_DIR/scripts/artifact.py publish <slug>
```

- **GitHub Pages**: a push to `main` deploys. If `publish` prints `CREATED=…`, commit that workflow too. Push, then wait for the run to pass.
- **Cloudflare**: `publish` builds and uploads. If it says the site does not ask for a login yet, follow [`SETUP.md`](SETUP.md), then publish again. Push the commit too.

Reply with the `URL=…` it prints.
