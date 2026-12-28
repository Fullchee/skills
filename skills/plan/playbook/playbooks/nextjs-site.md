# Next.js site

This page covers a public content site on Next.js and Vercel. It comes from portfolio (Next.js App Router, Tailwind 4, MDX).

## Next.js setup

- **Read the bundled Next.js docs before coding**: keep the block that `next dev` writes into `AGENTS.md`. It tells agents to read `node_modules/next/dist/docs/` first, since the current Next.js differs from their training data. Commit the block with your work, or `next dev` re-adds it as an uncommitted change. Tools: Next.js agent rules (TypeScript, proven in portfolio at AGENTS.md).
- **Use the App Router with MDX pages**: add `md` and `mdx` to `pageExtensions` and wrap the config with `@next/mdx`. Long text pages then stay in Markdown. Tools: @next/mdx (proven in portfolio at `next.config.mjs`, `mdx-components.tsx`, `app/uses/page.mdx`). Setup: `pageExtensions: ["js", "jsx", "md", "mdx", "ts", "tsx"]`.
- **Turn on React strict mode**: set `reactStrictMode: true`, so double renders expose unsafe effects in dev. Tools: Next.js config (proven in portfolio at `next.config.mjs`).
- **Use package subpath imports**: map `#*` in `package.json` `imports` and import as `#components/header`. Imports stay absolute without a bundler alias. Tools: Node subpath imports (proven in portfolio at `package.json` `imports`).
- **Build pages, lists and metadata from one catalog**: keep each record in one typed module and derive URLs, lists, the sitemap and metadata from it. A new page then needs one entry. Tools: TypeScript catalog (proven in portfolio at `lib/caseStudy.ts`, `lib/projects.ts`, commit 473150c).
- **Keep old URLs alive with permanent redirects**: list each moved path in `redirects()` with `permanent: true`. Shared links and search results keep working. Tools: Next.js `redirects` (proven in portfolio at `next.config.mjs`).
- **Load fonts locally**: load each `woff2` with `next/font/local` and expose it as a CSS variable on `<html>`. This removes a third-party font request and layout shift. Tools: next/font/local (proven in portfolio at `app/layout.tsx:11-27`, `app/fonts/`).

## Tailwind

- **Use Tailwind 4 with CSS-first config**: import Tailwind in one stylesheet and define tokens in `@theme`. The PostCSS plugin is the only build step. Tools: @tailwindcss/postcss (proven in portfolio at `postcss.config.mjs`, `styles/globals.css`). Setup: `@import "tailwindcss";` plus `@theme { … }`.
- **Name colors by role and redefine them for dark mode**: define `--color-page`, `--color-ink`, `--color-muted` and similar in `@theme`. Override them under `@media (prefers-color-scheme: dark)` and set `color-scheme: dark`. Components then never need `dark:` color pairs. Tools: CSS custom properties (proven in portfolio at `styles/globals.css`).
- **Style prose with the typography plugin**: add `@plugin "@tailwindcss/typography"` for MDX and long text. Tools: @tailwindcss/typography (proven in portfolio at `styles/globals.css`).
- **Sort Tailwind classes in the formatter**: point `sortTailwindcss.stylesheet` at the main stylesheet. Add the first sort commit to `.git-blame-ignore-revs`, so blame skips it. Tools: oxfmt (proven in portfolio at `.oxfmtrc.json`, `.git-blame-ignore-revs`), prettier-plugin-tailwindcss (untried).
- **Lint CSS**: run Stylelint with the standard config on every CSS file. Tools: stylelint-config-standard (proven in portfolio at `stylelint.config.ts`, `package.json` `lint:css`).
- **Give every focusable element a visible ring**: style `:focus-visible` with a 2px brand outline and an offset. Keyboard users see where they are. Tools: base layer CSS (proven in portfolio at `styles/globals.css`).

## Vercel deploys

- **Deploy through the Vercel Git integration**: Vercel builds each push and each PR. CI runs the build too, so a broken build fails the PR first. Tools: Vercel (proven in portfolio at `vercel.json`, `.github/workflows/ci.yml` `bun run build`).
- **Silence the Vercel GitHub bot**: set `"github": { "silent": true }`. Deploy status then stays in checks, not PR comments. Tools: vercel.json (proven in portfolio at `vercel.json`).
- **Add Vercel Analytics and Speed Insights**: render `<Analytics />` and `<SpeedInsights />` in the root layout. You get visits and real-user Core Web Vitals for free. Tools: @vercel/analytics, @vercel/speed-insights (proven in portfolio at `app/layout.tsx:96-97`).
- **Report errors to Sentry through a tunnel route**: wrap the config with `withSentryConfig` and set `tunnelRoute: "/monitoring"`. Ad blockers then cannot drop error reports. Print upload logs only in CI. Tools: @sentry/nextjs (proven in portfolio at `next.config.mjs`, `instrumentation.ts`, `app/global-error.tsx`).

## Animation

- **Install a motion skill set for agents**: vendor emilkowalski/skills into `.agents/skills/` and pin it by commit in `skills-lock.json`. Agents then build, audit and review motion against one craft bar. Tools: animate, animation-performance, review-animations, find-animation-opportunities, mobile-native (proven in portfolio at `.agents/skills/`, `skills-lock.json`, commit 44fd2f3). Exclude `.agents/skills/` from the formatter.
- **Wrap every motion in a reduced-motion check**: put transitions and keyframes inside `@media (prefers-reduced-motion: no-preference)`, and use Tailwind's `motion-safe:` variant for hover scale. Users who ask for less motion get none. Tools: CSS media query (proven in portfolio at `styles/globals.css:66-70`, `components/caseStudy/CaseStudyList.tsx:20`).
- **Animate only `transform` and `opacity`**: scale and slide with `transform`, never with width or position. The browser then composites the animation off the main thread. Tools: CSS transforms (proven in portfolio at `styles/globals.css` link underline `scaleX`), animation-performance skill.
- **Make sound feedback opt-out and shared**: store the choice in `localStorage` and notify every listener on change. One mute toggle then updates every button at once. Tools: `useSyncExternalStore` with a small store (proven in portfolio at `lib/soundPreference.ts`, commit 72be548).

## SEO and metadata

- **Set a title template and `metadataBase` in the root layout**: use `title.template: "%s | Site name"` and a default description. Relative Open Graph URLs then resolve. Tools: Next.js Metadata API (proven in portfolio at `app/layout.tsx:29-37`).
- **Build page metadata with one helper**: a `buildMetadata({ title, description, path, images })` helper fills title, description and Open Graph, with a default OG image. Every page then gets full OG tags. Tools: TypeScript helper (proven in portfolio at `lib/metadata.ts`).
- **Generate robots.txt and the sitemap from code**: write `app/robots.ts` and `app/sitemap.ts`, and build sitemap paths from the catalog. New pages join the sitemap on their own. Tools: Next.js `MetadataRoute` (proven in portfolio at `app/robots.ts`, `app/sitemap.ts`).
- **Allow AI search crawlers**: allow every user agent, which covers `OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot` and Googlebot. Blocking training bots is a separate choice and does not hide the site from AI search. Tools: robots rules (proven in portfolio at `app/robots.ts`, research in `docs/research/portfolio-site-in-the-age-of-ai.md`).
- **Add JSON-LD and escape it**: render a `<script type="application/ld+json">` with `ProfilePage` and `Person` (or the type that fits). Replace `<` with `\u003c`, so the data cannot close the tag. Tools: schema.org JSON-LD (proven in portfolio at `app/page.tsx:14-37`).
- **Serve llms.txt as a static route**: build it from the catalog in `app/llms.txt/route.ts` with `dynamic = "force-static"`. It is cheap, but Google says AI features do not need it. Tools: Next.js route handler (proven in portfolio at `app/llms.txt/route.ts`).
- **Hold Core Web Vitals and accessibility bars**: aim for LCP up to 2.5 s, INP up to 200 ms and CLS up to 0.1 at the 75th percentile. Meet WCAG 2.2 AA in both themes. Tools: Speed Insights (proven in portfolio), source `docs/research/portfolio-site-in-the-age-of-ai.md`.
- **Keep a product brief for design agents**: write `PRODUCT.md` with users, purpose, positioning and constraints. Design and copy agents then work toward one goal. Tools: impeccable product schema (proven in portfolio at `PRODUCT.md`).

## Images

- **Render images with `next/image`**: give each one `width`, `height` and a real `alt`. Fixed sizes stop layout shift. Tools: next/image (proven in portfolio at `components/homePage/intro.tsx:20-26`).
- **Preload the largest above-the-fold image**: add `preload` to the hero image, so it does not delay LCP. Tools: next/image `preload` (proven in portfolio at `components/homePage/intro.tsx`).
- **Allow-list remote image hosts**: list each CDN in `images.remotePatterns`. Next.js then optimizes those images and rejects others. Tools: Cloudinary (proven in portfolio at `next.config.mjs`).
- **Compress images before committing**: shrink PNG and JPEG at quality 85 to 92, and skip any image whose score drops below 80. One pass cut 8.3 MB to 5.0 MB. Tools: slimdeer (proven in portfolio, commit 0d7af08), sharp (proven as a dependency in portfolio `package.json`).
- **Delete images the site no longer uses**: remove local copies once a CDN hosts them. Tools: git (proven in portfolio, commit e951e3a), fallow dead-code (untried for images).

## Open questions

- No conflicts found: portfolio is the only Next.js repo.
