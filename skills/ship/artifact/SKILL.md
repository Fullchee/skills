---
name: artifact
description: Build a page (report, explainer, chart, diagram, small tool) as MDX and publish it to the user's own Cloudflare site, instead of claude.ai. Use when the user asks for an artifact or shareable page on their own site, or wants to edit or set up that site.
argument-hint: "[what the page should show]"
---

# artifact

Write one MDX page in the user's **artifacts site**, publish it, and reply with its URL. The site is an Astro project on Cloudflare Workers static assets.

`$SKILL_DIR` is this skill's base directory.

## 1. Find the site

```bash
python3 $SKILL_DIR/scripts/artifact.py where
```

It prints the site's folder, visibility and URL. If it exits 1 with "No artifacts site", read [`SETUP.md`](SETUP.md) and set one up first.

## 2. Write the page

Create `src/pages/a/<slug>.mdx` in the site. To change a page, edit its file: the URL stays the same.

```mdx
---
layout: ../../layouts/Artifact.astro
title: Sleep in March
description: Bedtime drifted by 40 minutes, mostly on weekends.
date: 2026-03-31
---
import Callout from "../../components/Callout.astro";
import Chart from "../../components/Chart.tsx";

<Callout>Weekend bedtimes explain most of the drift.</Callout>

<Chart
  client:visible
  label="Hours slept per week"
  data={[{ week: "1", hours: 7.5 }, { week: "2", hours: 6.9 }]}
  x="week"
  series={["hours"]}
/>
```

- **Title**: the layout renders `title` and `description` from the frontmatter, so start the body at `##`.
- **State and events**: MDX holds no component state. Put an interactive part in `src/components/<Name>.tsx` and render it with `client:visible`, or `client:load` when it is the first thing on screen. Without a `client:` directive it stays static HTML.
- **Reuse**: look in `src/components/` before you write a component.
- **Literal `{` and `<`**: escape them in prose (`\{`, `\<`) or put them in backticks; MDX reads them as code.
- **Existing HTML file**: put a self-contained page at `public/a/<slug>.html`. It publishes at the same URL shape and skips the layout.

## 3. Check it

Run `bun run dev` in the site, open `/a/<slug>`, and look at it at desktop and phone widths, in light and dark. The page is ready when the build prints no error and every chart and control works.

## 4. Publish

On a `public` site, everyone on the internet can read the page. Before you publish personal, work or customer data there, name that data and get the user's yes.

```bash
python3 $SKILL_DIR/scripts/artifact.py publish <slug>
```

It builds, deploys and prints `URL=…`. On a `private` site it first checks that Cloudflare Access asks for a login, and deploys nothing when it does not: relay that error with the fix from [`SETUP.md`](SETUP.md#turn-on-access).

Commit the page in the site's repo, then reply with the URL.
