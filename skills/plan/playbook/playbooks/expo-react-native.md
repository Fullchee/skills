# Expo and React Native app

This page covers an Expo app with Expo Router, EAS Update and a web build.

Cross-cutting setup (linting, hooks, CI gates, Renovate, Stryker, fast-check, agent files) lives in `every-project.md`. This page names only the React Native parts of it.

## Expo and EAS setup

- **Read the docs for your SDK first**: Expo ships breaking changes every SDK release. Before touching an Expo, EAS or React Native API, read the `expo` major in `package.json` and fetch `https://docs.expo.dev/versions/v<major>.0.0/`. Start other questions at `https://docs.expo.dev/llms.txt`. Tools: Expo docs (TypeScript, proven). Setup: copy the "check the docs" section into AGENTS.md.
- **Add native deps with `expo install`**: it picks the version that matches the SDK, so the native code and JS agree. Tools: `bunx expo install <pkg>` (TypeScript, proven). Setup: `bunx expo install <package>`.
- **Continuous Native Generation**: treat `android/` (and `ios/`) as generated and gitignored. Configure native behaviour in `app.json` and config plugins, never by hand in the native folder, so `expo prebuild` can rebuild it any time. Tools: Expo prebuild (TypeScript, proven). Setup: add `android/` and `ios/` to `.gitignore`.
- **Config plugins in TypeScript, exported pure functions**: write each plugin as a pure transform (`signReleaseBuilds(gradle)`, `addAlarmActivity(manifest)`) wrapped by a `with*` mod, so Jest can test the transform. If the template text the plugin patches is missing, throw, so an SDK upgrade fails loud. Tools: `expo/config-plugins` (TypeScript, proven). Setup: list `./plugins/<name>.ts` in `app.json` `plugins`.
- **Keep Metro, Babel and fingerprint configs CommonJS**: Expo and Sentry pin different Metro versions, so a typed Metro config needs casts. `@expo/fingerprint` loads only `.js` and `.cjs`. Tools: `metro.config.cjs`, `babel.config.cjs`, `fingerprint.config.cjs` (proven). Setup: name the files `.cjs` with `"type": "module"` in `package.json`.
- **Typed routes from `postinstall`**: run `expo customize tsconfig.json` in `postinstall` and never write `expo-env.d.ts` by hand. A hand-written one makes `Href` a `string` on one machine and a route union on another. In CI, run `bun run postinstall` after a `node_modules` cache hit. Tools: Expo typed routes (TypeScript, proven). Setup: `"experiments": { "typedRoutes": true }` in `app.json`.
- **React Compiler on**: let the compiler memoize instead of hand-written `useMemo` and `useCallback`. Tools: React Compiler (TypeScript, proven). Setup: `"experiments": { "reactCompiler": true }`.
- **Typed env through one schema**: declare every env var in `.env.schema` and read it as `import { ENV } from 'varlock/env'`, never `process.env`. Every value is inlined into the bundle, so never put a secret there. Metro must add the env hash to its cache key, or it serves stale values. Tools: varlock with `@varlock/expo-integration` (TypeScript, proven). Setup: varlock Babel plugin plus `withVarlockMetroConfig`.
- **Install the Expo agent skills**: pin `expo/skills` (router, data fetching, animation, EAS update, upgrade, module, dev client) and lock their hashes, so agents follow current Expo guidance. Tools: `skills-lock.json` (proven). Setup: add `expo/skills` entries for `expo-router`, `expo-data-fetching`, `expo-animation`, `eas-update`, `expo-upgrade`, `expo-module`, `expo-dev-client`.
- **No Expo Go once you add native code**: Expo Go has no custom native modules. Build a dev client and skip any Expo Go code path. Tools: `expo run:android` dev build (proven). Setup: `bunx expo run:android`.

## Routing

- **Expo Router with a thin entry file**: point `main` at `src/entry.ts`, which imports `expo-router/entry` and registers headless tasks (notification actions, background jobs) that Android starts without a route. Tools: Expo Router (TypeScript, proven). Setup: `"main": "src/entry.ts"`.
- **Routes in `src/app`, app code beside them**: keep routes in `src/app`, app-only code in `src/components`, `src/lib`, `src/hooks`, shared UI in `src/ui` and pure logic in `src/core`. Tools: `@/` path aliases (proven). Setup: `"paths": { "@/*": ["./src/*"] }`.
- **Anchor deep links to the tabs**: export `unstable_settings = { anchor: "(tabs)" }` from the root layout, so a deep link or launcher shortcut still has the tabs to go back to. Tools: Expo Router (proven). Setup: one export in `src/app/_layout.tsx`.
- **Keep every URL working**: list each route's public URL in a parity doc and read it before moving or renaming a route. Tools: a Markdown doc (proven). Setup: `docs/url-parity.md`.
- **Clear tab params with the navigation object**: use `useNavigation().setParams`. `router.setParams` targets the root route, so the tab keeps its params. Tools: Expo Router (proven). Setup: none.
- **Catch render errors in a route `ErrorBoundary`**: show a plain-words crash screen with a way back home, and send the raw error to Sentry. Tools: `ErrorBoundaryProps` from `expo-router`, `@sentry/react-native` `wrapExpoRouterErrorBoundary` (proven). Setup: export `ErrorBoundary` from the root layout.

## Native modules

- **Local Expo module in `modules/<name>`**: put native code in a local Expo module with its own `expo-module.config.json`, a typed `requireNativeModule<…>()` wrapper and a config plugin for manifest entries. Tools: Expo Modules API (Kotlin, proven), Swift Expo module (untried). Setup: `bunx create-expo-module --local`.
- **Load platform code through file suffixes**: import native-only code from `.android.ts` (or `.native.ts`) files and give web a `.web.ts(x)` twin, so web never loads a native module. Tools: Metro platform extensions (TypeScript, proven). Setup: name files `<name>.android.ts` and `<name>.ts`.
- **Native unit tests run from Gradle**: test widget and module logic with JUnit through the module's Gradle task. Tools: JUnit (Kotlin, proven), XCTest (Swift, untried). Setup: `./gradlew :<module>:testDebugUnitTest` from `android/`.
- **Polyfill what Hermes lacks**: Hermes can miss newer methods (`toSorted`) that Jest and web have, so the native app crashes while tests pass. Polyfill them in one file imported first by the root layout. Tools: a polyfill module (TypeScript, proven). Setup: `import "@/lib/array-copy-methods"` as the root layout's first line.
- **A new APK is not a blocker**: if a feature needs a native module or config plugin, add it. The owner rebuilds the APK. Tools: none (proven). Setup: copy the rule into AGENTS.md.

## Android build and release

- **Local release APK beats EAS Build**: build the sideload APK locally with `expo prebuild` plus Gradle. The EAS free tier allows 15 Android builds a month. Agents never start `eas build` and never build a release APK unless asked, since one takes 13 to 35 minutes. Tools: `scripts/build-apk.sh` (Gradle, proven). Setup: `bun run android:apk`.
- **Fast local Gradle builds**: build only `arm64-v8a`. Use the Gradle build cache, and `ccache` with `CCACHE_BASEDIR=$HOME` so worktrees share hits. Skip minify, PNG crunch and lint-vital for a personal sideload. Rerun `createBundleReleaseJsAndAssets`, because it misses `.css` changes. Tools: Gradle, ccache (proven). Setup: copy the `GRADLE_ARGS` block.
- **Sign releases with your own key**: the template signs release builds with a public debug key, so anyone can ship an APK that installs over yours. A config plugin swaps in a keystore read from env vars kept outside the repo. The build script refuses to run without them. Tools: `plugins/release-signing.ts` (Gradle, proven). Setup: `scripts/setup-release-keystore.sh`, then `APP_KEYSTORE_PATH` in `mise.local.toml`.
- **Keep `versionCode` local**: set `cli.appVersionSource: "local"` in `eas.json`, so an EAS-built APK never outranks a local one. Android refuses to install a lower `versionCode`. Tools: EAS CLI (proven). Setup: `"appVersionSource": "local"`.
- **Ship APKs as GitHub Releases with their fingerprint**: publish the APK plus `runtime-version.txt` to the latest release. The app compares it with its own runtime and shows an Install toast. Tools: `gh release create` (proven). Setup: `unzip -p app.apk assets/fingerprint > runtime-version.txt`.
- **Upload source maps only with a token**: with no `SENTRY_AUTH_TOKEN`, set `SENTRY_DISABLE_AUTO_UPLOAD=true`, so the build still passes. Use `getSentryExpoConfig` in Metro so debug IDs match maps without a release name. Tools: `@sentry/react-native` (proven). Setup: `getSentryExpoConfig(__dirname)` in `metro.config.cjs`.
- **Restore `package.json` after prebuild**: `expo prebuild` rewrites the `android` and `ios` scripts to `expo run:*`. Back it up and restore it in the build script. Tools: bash trap (proven). Setup: copy the backup and `trap` lines.
- **Block unused permissions**: list permissions you never want in `android.blockedPermissions`, and turn off unused plugin defaults (background location, camera, microphone). Tools: `app.json` (proven). Setup: `"blockedPermissions": [...]`.

## OTA updates

- **Publish every `main` push with `eas update`**: CI runs `eas update --channel production` after the backend deploy, so a phone never calls an API the server lacks. Use the commit subject as the message. Tools: EAS Update from GitHub Actions (proven). Setup: `bunx eas-cli@<pinned> update --channel production --platform android --environment production --message "$(git log -1 --format=%s)" --non-interactive`.
- **Fingerprint runtime version**: use `runtimeVersion.policy: "fingerprint"`, so an update reaches only builds with the same native code. `appVersion` trusts a person to bump the version. One missed bump crashes the app. Tools: `expo-updates` (proven). Setup: `"runtimeVersion": { "policy": "fingerprint" }`.
- **Keep scripts out of the fingerprint**: skip `PackageJsonScriptsAll` and `EasJson` in `fingerprint.config.cjs`, so a dev-script edit never strands installed builds. Tools: `@expo/fingerprint` (proven). Setup: copy the `sourceSkips` list.
- **Flag a changed fingerprint**: in CI, compare `expo-updates runtimeversion:resolve` with the last update's runtime. On a change, post a warning and reopen one reused "Rebuild the APK" issue. Tools: GitHub Actions plus `gh issue` (proven). Setup: copy the fingerprint step from `ci.yml`.
- **Key the persisted cache on the update id**: an `eas update` keeps `expo.version`, so include `Updates.updateId` in the cache version, or a restored cache lacks new API fields. Tools: `expo-updates` (proven). Setup: `cacheVersion(Constants.expoConfig?.version, Updates.updateId)`.
- **One channel for one audience**: skip `preview` and `development` channels until someone installs those builds. Tools: EAS channels (proven). Setup: `"expo-channel-name": "production"` in `app.json` `updates.requestHeaders`.
- **CI auth with `EXPO_TOKEN`, never `eas login`**: keep the token in a repo secret and in untracked `mise.local.toml`. Set `EXPO_NO_TELEMETRY=1` in CI. Tools: EAS CLI (proven). Setup: `scripts/setup-eas-update.sh`.

## Expo web

- **Export web as a single-page app served by the backend**: `web.output: "single"`, then `expo export -p web` into `dist`, served as Worker static assets. Tools: Expo web export (TypeScript, proven), Cloudflare Workers assets (proven). Setup: `bunx expo export -p web`.
- **Async routes on web only**: set `extra.router.asyncRoutes.web: true` to split the web bundle per route. Tools: Expo Router (proven). Setup: `"asyncRoutes": { "web": true }`.
- **Proxy `/api` through Metro in local web preview**: web calls its own origin, so Metro forwards `/api/*` to the local API with no CORS. The proxy refuses any non-local target. Tools: Metro `server.enhanceMiddleware` (proven). Setup: `bun run web`.
- **Web-specific presentation through `Platform.select`**: render modals as transparent routes with no animation on web. Write web-only Tailwind classes as `web:` in `className`. Tools: React Native `Platform` (proven). Setup: none.

## State and data fetching

- **TanStack Query with a persisted cache**: wrap the root layout in `PersistQueryClientProvider` and persist only queries marked `meta: { persist: true }`. Tools: `@tanstack/react-query`, `@tanstack/react-query-persist-client` (TypeScript, proven). Setup: `bunx expo install @tanstack/react-query @tanstack/react-query-persist-client`.
- **Offline-first defaults**: set `networkMode: "offlineFirst"` so cached data shows first. Set `gcTime: Infinity`, never a long finite value. Above about 24.8 days it overflows `setTimeout` and collects at once. Tools: TanStack Query (proven). Setup: `createQueryClient()` defaults.
- **Durable mutation queue**: register mutation defaults on the client, not in hooks, so a mutation restored after restart still knows how to replay. Resume pending mutations at start, since `resumePausedMutations` skips ones that were mid-retry. Tools: TanStack Query (proven). Setup: `client.setMutationDefaults(...)` per mutation key.
- **Wire online and focus managers to native events**: drive `onlineManager` from the network state and `focusManager` from `AppState` in a `.native.ts` file. Tools: `expo-network`, `AppState` (proven). Setup: one `connectivity.native.ts` plus a web twin.
- **Parse outside data with zod**: parse API responses, storage and model output with a `zod/mini` schema and derive the type from it. Never cast `as T`. Tools: zod (TypeScript, proven). Setup: `import * as z from "zod/mini"`.

## Animation

- **Reanimated 4 with Worklets**: animate with `react-native-reanimated` and `react-native-worklets`, installed with `expo install`. Tools: Reanimated (TypeScript, proven). Setup: `bunx expo install react-native-reanimated react-native-worklets`.
- **Respect reduced motion**: pass `reduceMotion: ReduceMotion.System` to timings and layout animations, and check `useReducedMotion()` for `Animated` fallbacks. Tools: Reanimated (proven). Setup: `FadeIn.duration(200).reduceMotion(ReduceMotion.System)`.
- **Animation review skills**: install `emilkowalski/skills` (`animate-expo`, `review-animations`, `find-animation-opportunities`) alongside `expo/skills` `expo-animation`. Tools: agent skills (proven). Setup: add the entries to `skills-lock.json`.

## Jest setup for React Native

- **`jest-expo` preset, guarded**: extend the preset's `transformIgnorePatterns` with your ESM packages. Assert the preset's pattern shape, so a preset change fails loud. Spread the preset's `haste` back in, since Jest replaces it. Tools: jest-expo (TypeScript, proven). Setup: copy `jest.config.ts`.
- **Separate Node config for pure logic**: test `src/core` with `testEnvironment: "node"` and `ts-jest`, a fixed `TZ`, and its own coverage folder. It runs faster and proves the code has no React Native imports. Tools: ts-jest (proven). Setup: `bun run test:core`.
- **Fake timers everywhere, minus microtasks**: `fakeTimers: { enableGlobally: true, doNotFake: ["queueMicrotask", "nextTick"] }` lets `userEvent` skip React Native's 130 ms press wait while React's renderer still flushes. Move the clock with `jest.advanceTimersByTime`. Tools: Jest (proven). Setup: copy the `fakeTimers` line.
- **`userEvent` for presses and typing**: use `userEvent.press` and `paste`. Keep `fireEvent` for layout, scroll, blur and events with a payload. Tools: `@testing-library/react-native` (proven). Setup: `const user = userEvent.setup()`.
- **Unref TanStack timers, never `--forceExit`**: set `timeoutManager.setTimeoutProvider` with `.unref()` timers in `jest/setup.ts`, so gc and retry timers never hold Jest open. A hang means a new open handle. Find it with `--detectOpenHandles`. Tools: TanStack Query, Jest (proven). Setup: copy the `timeoutManager` block.
- **Mock native SDKs in one setup file**: mock Reanimated, gesture handler, Sentry, your local native module and `expo-crypto`'s `randomUUID`. Reanimated 4's bundled mock needs the native Worklets module, so write a local mock. The real Sentry SDK starts an interval. The jest-expo `randomUUID` returns `undefined`. Tools: Jest (proven). Setup: `setupFiles: ["<rootDir>/jest/setup.ts"]`.
- **Router tests**: in a suite that calls `renderRouter(APP_DIR)`, add `beforeAll(() => preloadRoutes(APP_DIR))`, or the first test outlasts the timeout. Mock the data provider with a real `QueryClientProvider`, because the root layout calls `useQueryClient()`. Tools: `expo-router/testing-library` (proven). Setup: `testTimeout: 30_000`.
- **Test loading, error and offline states**: give the test a fresh `QueryClient` with `retry: false`, hold loading with `Promise.withResolvers`, and go offline with `act(() => setOnline(false))`. Tools: TanStack Query (proven). Setup: `noRetryClient()` helper.
- **Keep coverage `roots` wide**: Jest only counts never-imported files under `roots`, so an untested file is missing from the report. Tools: Jest (proven). Setup: `roots: ["<rootDir>/src"]`.
- **Import icons per file**: import each icon from `lucide-react-native/icons/<name>` and map it to the CommonJS build in Jest. The package entry loads about 4,600 files. Tools: lucide-react-native (proven). Setup: one `moduleNameMapper` entry.
- **Fast Jest crawl**: `haste.forceNodeFilesystemAPI: true` and `maxWorkers: "50%"` speed Jest up on a laptop with on-access antivirus. Tools: Jest (proven). Setup: copy both keys.
- **Stryker needs a Babel 7 pin**: keep `@babel/core` 7 a direct devDependency and block its major in Renovate. Stryker pulls Babel 8. Without the pin, bun hoists it over Expo's Jest preset, and every suite fails with `Requires Babel "^7.0.0-0"`. Tools: Stryker with jest-runner (proven). Setup: `"@babel/core": "7.x"` in devDependencies.

## Device testing

- **Maestro smoke flows on the emulator**: run Maestro flows for the key screens before a release, outside CI. Flows clear app data, so run them only on an emulator. Tools: Maestro (YAML, proven), Detox (TypeScript, untried). Setup: `bun run e2e`.
- **Hermetic E2E**: in E2E mode, swap the auth module through Metro's `resolveRequest`. Serve a fresh local API with seeded data, and refuse any non-local API URL. Turn off Expo, Maestro and wrangler telemetry. Tools: Metro resolver, wrangler dev (proven). Setup: `APP_E2E=1` plus `EXPO_PUBLIC_API_URL=http://10.0.2.2:<port>`.
- **Emulator with enough cores**: give the AVD 4 cores and 4 GB RAM. With 1 core, System UI ANRs fail every flow. Tools: Android emulator (proven). Setup: `bun run emulator`.
- **Run with `expo run:android`, not `expo start`**: `expo start` opens the installed dev build, which throws "Cannot find native module" for native code added since. Tools: Expo CLI (proven). Setup: `bunx expo run:android`.
- **Keep port 8081 for the emulator's Metro**: the debug build loads from the host's 8081 (`10.0.2.2`) and ignores `adb reverse`. Other Metro servers take another port. To edit code live, start Metro without `CI=1`, because CI mode turns off the watcher. Tools: Metro (proven). Setup: `PREVIEW_PORT` starting at 8091.
- **Redraw widgets without force-stop**: install with `./gradlew :app:installDebug` and redraw with `adb shell am broadcast`. `am force-stop` blanks placed widgets. Tools: adb (proven). Setup: `adb shell am broadcast -a <action> -n <package>/<widget class>`.

## Observability

- **Sentry from boot**: call `Sentry.init` before the first render. Skip it with no DSN. Tag `release` with the app version plus the EAS update id. Put the DSN in EAS environment variables too, because `eas update` reads EAS env, not GitHub's. Tools: `@sentry/react-native` (proven). Setup: `@sentry/react-native` plugin in `app.json`, `bunx eas-cli env:create --environment production`.

## Gotchas

- **Renovate leaves Expo SDK pins alone**: disable Renovate for `expo`, `expo-*`, `react`, `react-native`, `react-native-*`, `jest-expo` and `babel-preset-expo`. Move them with `bunx expo install --fix` and `expo-doctor`. Label native modules outside the SDK `native-risk` with no automerge, because a bump needs a new build. Tools: Renovate (proven). Setup: copy the two package rules.
- **Trusted install scripts**: bun runs only the install scripts that `trustedDependencies` lists. After adding a native dependency, run `bun pm untrusted` and trust what it needs. Tools: bun (proven). Setup: `bun pm untrusted`.
- **Resolve package files with `require.resolve`**: never hard-code a `node_modules` path in Jest or Metro config. The linker decides where packages live. Tools: Node (proven). Setup: `path.dirname(require.resolve("<pkg>/<sub>"))`.

## Open questions

- None.
