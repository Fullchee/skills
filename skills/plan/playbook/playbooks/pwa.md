# Progressive web app

This page covers an installable single-page web app with its own API. It comes from prices (TanStack Start on Cloudflare) and an Expo web app.

## Web manifest and installability

- **Ship a web manifest**: put `manifest.webmanifest` in `public/` with `name`, `short_name`, `description`, `start_url: "/"`, `display: "standalone"`, `background_color` and `theme_color`. Browsers need it to offer "Install". Tools: web manifest (TypeScript web, proven in prices at `public/manifest.webmanifest`). Setup: copy that file and change the names and colors.
- **Give three icon sizes**: list an SVG (`sizes: "any"`), a 192px PNG and a 512px PNG marked `"purpose": "any maskable"`. Android needs the PNGs for the install prompt and the maskable one for adaptive icons. Tools: static PNG and SVG files (proven in prices at `public/icon-192.png`, `public/icon-512.png`, `public/icon.svg`). Setup: the `icons` array in `public/manifest.webmanifest`.
- **Add an apple-touch-icon**: link a PNG `apple-touch-icon` in the document head. iOS ignores manifest icons and SVG touch icons. Tools: `<link rel="apple-touch-icon">` (proven in prices at `src/routes/__root.tsx:17-18`). Setup: `{ rel: "apple-touch-icon", href: "/apple-touch-icon.png" }`.
- **Link the manifest and match theme-color**: link the manifest and set a `theme-color` meta that matches the manifest's `theme_color`. The browser chrome and the installed app then share one color. Tools: TanStack Router `head()` (proven in prices at `src/routes/__root.tsx:6-20`), Expo `app.json` `web` block (Expo web, untried for manifests). Setup: `links: [{ rel: "manifest", href: "/manifest.webmanifest" }]`.

## Offline behaviour

- **Precache the app shell with a service worker**: generate `sw.js` with Workbox `generateSW` over the built client folder, with `navigateFallback: "/index.html"`. The app then opens with weak or no signal. Tools: workbox-build (TypeScript, proven in prices at `scripts/build-sw.ts`), vite-plugin-pwa (Vite, untried: prices rejected it, see Gotchas). Setup: `"build": "vp build && node scripts/build-sw.ts"`.
- **Keep API routes out of the navigation fallback**: add the API prefix to `navigateFallbackDenylist`. Otherwise the service worker answers an API call with the HTML shell. Tools: Workbox (proven in prices at `scripts/build-sw.ts:10-11`). Setup: `navigateFallbackDenylist: [/^\/_serverFn\//u]`.
- **Register the service worker only in production builds**: guard `navigator.serviceWorker.register("/sw.js")` with `import.meta.env.PROD`. The dev server builds no service worker. Tools: Vite env flags (proven in prices at `src/routes/__root.tsx:25-28`). Setup: `if (import.meta.env.PROD) void navigator.serviceWorker.register("/sw.js");`.
- **Persist the query cache for offline reads**: wrap the app in `PersistQueryClientProvider`, set `networkMode: "offlineFirst"`, and persist only queries that opt in through `meta.persist`. Screens show cached data first. They refetch once the network is back. Tools: TanStack Query persist client (Expo web, proven). Setup: `createQueryClient()` in `src/lib/data/query-client.ts`.
- **Version the persisted cache**: key it on the app version plus the deployed update id, and drop it after a max age. An over-the-air update keeps the version number. Without the update id, a new API field meets an old cache. Tools: custom persister with zod checks (proven).
- **Queue writes made offline**: persist pending mutations, retry network and signed-out errors forever, give 5xx a few tries, and never retry a 4xx. A capture then survives a lost connection or an app restart. Tools: TanStack Query mutations (proven). Setup: `mutations: { retry: shouldRetryCapture, retryDelay: backoff, gcTime: Infinity }`.
- **Disable online-only forms while offline**: read `onlineManager` through `useSyncExternalStore` and disable forms that cannot queue. The user sees why a button is dead. Tools: TanStack Query `onlineManager` (proven).
- **Write offline sync research before building it**: compare sync engines against your database before picking one. Most hosted engines need Postgres, so a D1 app hand-builds a command queue. Tools: research doc (proven).

## SPA mode and hosting

- **Prerender one shell and serve it for every path**: build a single `index.html` and let the host return it for unknown paths. One cached shell opens offline, and server rendering adds nothing behind a login. Tools: TanStack Start `spa: { enabled: true }` (proven in prices at `vite.config.ts:13-15`, decision in `docs/adr/0003-tanstack-start-spa-mode.md`), Expo `web.output: "single"` (Expo web, proven). Setup: Cloudflare `"assets": { "not_found_handling": "single-page-application" }` in `wrangler.jsonc`.
- **Run the Worker only for API paths**: list the API prefix in `run_worker_first`, so static files skip the Worker. Only data requests pay for the auth check and the database. Tools: Cloudflare Workers static assets (proven in prices at `wrangler.jsonc` `"/_serverFn/*"`).
- **Cache hashed bundles forever**: send `Cache-Control: public, max-age=31536000, immutable` for fingerprinted assets. Their names change on every build, so a long cache is safe. Tools: Cloudflare `_headers` (proven).
- **Record the SPA choice in an ADR**: state why not server rendering and what moving back costs. Tools: ADR (proven in prices at `docs/adr/0003-tanstack-start-spa-mode.md`).

## Routing

- **Use file-based, typed routes**: let the router generate the route tree and route types. A broken link fails the type check. Tools: TanStack Router (proven in prices at `src/routeTree.gen.ts`), Expo Router `typedRoutes` (proven).
- **Never write generated route types by hand**: let the install or dev step write them. A hand-written file makes `Href` a string on one machine and a route union on another. Tools: Expo postinstall (proven).
- **Keep every public URL working**: list each URL and its route file in a table, and test each row. To move a route, add a redirect that keeps ids and query strings. Installed apps and bookmarks hold old URLs. Tools: Jest parity test (proven).
- **Turn on scroll restoration**: create the router with `scrollRestoration: true`, so Back returns to the same spot. Tools: TanStack Router (proven in prices at `src/router.tsx:5`).

## Data fetching

- **Fetch in route loaders through server functions**: a route's `loader` calls a `createServerFn` handler. Give each route a `pendingComponent` and an `errorComponent`. The shell stays static, and every data request goes through one place. Tools: TanStack Start server functions (proven in prices at `src/routes/index.tsx`).
- **Guard every server function with one global middleware**: register the auth check as `functionMiddleware` in `createStart`. No server function can skip it. Tools: TanStack Start middleware (proven in prices at `src/start.ts`).
- **Show a sign-in message for an expired session**: an expired Cloudflare Access session redirects the call cross-origin, which throws. The route's `errorComponent` links to `/sign-in`, never says to reload: the service worker answers a reload from its cache, so Access never sees it. Keep `/sign-in` and `/cdn-cgi/` out of the cached navigations, because the Access login returns through `/cdn-cgi/access/`. Tools: TanStack Router `errorComponent`, Workbox `navigateFallbackDenylist` (tested in prices against a local stand-in for Access, at `scripts/network-paths.ts`). Setup: `/sign-in / 302` in `public/_redirects`.
- **Call the API on the same origin in dev**: proxy `/api/*` from the dev server to the local Worker and leave the API URL unset on web. This removes CORS, and dev cannot reach production by accident. Tools: Metro proxy (proven), Vite plus Cloudflare plugin (proven in prices at `vite.config.ts`).
- **Parse outside data with a schema**: parse API responses and stored data with a `zod/mini` schema and derive the type from it. Never cast with `as T`. Tools: zod/mini (proven).
- **Set `gcTime: Infinity` for persisted queries**: a finite value above about 24.8 days overflows `setTimeout` and collects the query at once. Tools: TanStack Query (proven).

## Platform code

- **Split web and native code into file twins**: write `name.ts` for web and `name.native.ts` for native, with the same exports. Screens import one name and the bundler picks the file. Tools: Metro platform extensions (Expo web, proven).
- **Write web-only classes as `web:` variants**: put them in `className`, not inside `Platform.select`, so the class linter can read them. Tools: Uniwind (proven).

## Screenshots and responsive checks

- **Screenshot changed routes against seeded local data**: one script starts a seeded local API and the dev server. It shoots each route and prints console errors, failed requests and 4xx or 5xx responses. Agents see their UI change without touching production. Tools: Playwright Chromium (TypeScript, proven), agent-browser (untried). Setup: `"screenshot:web": "scripts/web-preview.sh node scripts/screenshot-web.ts"`.
- **Check three widths before finishing a layout change**: shoot 1440, 1024 and 390px. These cover desktop, the wide-layout breakpoint and a phone. Tools: Playwright viewport (proven).
- **Warm the bundle before the first page load**: fetch the bundle once when the preview starts, so the first screenshot does not time out. Tools: curl in the preview script (proven).
- **Run the web preview without `CI=1`**: CI mode stops Metro's file watcher, so edits never reach the page. The preview script fails when it sees "reloads are disabled". Tools: Metro (proven).

## Testing

- **Test offline, error and loading branches**: give each test a fresh `QueryClient` with `retry: false`, hold loading with `Promise.withResolvers`, and drop the connection with `act(() => setOnline(false))`. Tools: Jest with Testing Library (Expo web, proven), Vitest (TypeScript, untried for this).
- **Drop the framework plugins under the test runner**: the Cloudflare Vite plugin starts workerd, which cannot load Vitest. Tests reach D1 through `getPlatformProxy`. Tools: Vitest via Vite+ (proven in prices at `vite.config.ts:5-8`).

## Release

- **Build the web app, migrate, then deploy in one job**: run `expo export -p web` (or `vp build`), apply D1 migrations, then `wrangler deploy`. The server never runs code that expects a column the database lacks. Tools: GitHub Actions release job (proven), `bun run deploy` (proven in prices at `package.json`).
- **Keep a local deploy script for when CI is down**: refuse to run unless the checkout is clean and equals `origin/main`. Production then only runs pushed code. Tools: bash script (proven).

## Gotchas

- **Write the service worker after the shell exists**: TanStack Start writes `index.html` after Vite's build hooks finish, so vite-plugin-pwa cannot precache it. Run Workbox as a separate step after the build. Source: prices/docs/adr/0003-tanstack-start-spa-mode.md:16.
- **Set the shell flag as a Worker var**: Start's prerender sets `TSS_SHELL` in Node, which the Cloudflare preview Worker cannot see. Set `"TSS_SHELL": "true"` in `wrangler.jsonc` `vars`. Source: prices/docs/adr/0003-tanstack-start-spa-mode.md:17.
- **Turn off Worker preview URLs behind Access**: set `"preview_urls": false`, or preview URLs bypass a hostname-based Access guard. Source: prices/wrangler.jsonc.
- **Expect loaders to fail offline**: in SPA mode loaders run in the browser and call the network. Show an error state, or queue writes. Source: prices/docs/adr/0003-tanstack-start-spa-mode.md:21.
- **Add COOP and COEP headers before using expo-sqlite on web**: its wasm build needs them.

## Conflicts

Repos differed on these. Use the choice below.

- **Offline strategy**: do both. Precache the shell with Workbox, as prices does, and persist the TanStack Query cache with an offline write queue.
- **Data fetching**: use TanStack Query hooks against a `/api/*` Worker, not route loaders through server functions.
