# macOS Swift app

Practices for a SwiftPM-only macOS app (menu-bar app, daemon and CLI companion), harvested from pomodoro and cronbar.

## Project layout

- **SwiftPM only, no Xcode project**: build, test and run with `swift build`, `swift test` and `swift run`. A script assembles the `.app` bundle. This keeps the repo diffable and agent-friendly. Tools: SwiftPM (Swift, proven in pomodoro at `Package.swift`, cronbar at `Package.swift`). Setup: `// swift-tools-version:6.2` and a `scripts/build-app.sh` or `just app` recipe.
- **Pure core target, thin app shell**: put parsing, state and rules in a `<Name>Core` library that imports Foundation only. Keep SwiftUI views, `Process` calls and system APIs in the executable target. Only the core needs broad tests. Tools: SwiftPM targets (Swift, proven in cronbar at `Package.swift` and pomodoro at `Package.swift`). Setup: `.target(name: "XCore")`, `.executableTarget(name: "X", dependencies: ["XCore"])`. Source: pomodoro/docs/research/swift-engineering-practices.md section 4.
- **One target per process**: give the app, the root daemon and the CLI each their own executable target over one shared core. A CLI's parsing lives in its own library target (`PomoCLI`) so tests can drive it. Tools: SwiftPM (Swift, proven in pomodoro at `Package.swift`). Setup: products `Pomodoro`, `pomodorod` and `pomo`, with targets `PomodoroCore` and `PomoCLI`.
- **Structs by default, untyped throws, explicit Sendable**: use a class only for identity or shared mutable state. Use `throws(E)` only for errors handled inside the module. Mark public types `Sendable` by hand. Source: pomodoro/docs/research/swift-engineering-practices.md section 4.
- **Doc comment on every public symbol**: swift-format enforces it, so the core reads well in Quick Help. Skip DocC unless the library is published. Tools: swift-format `AllPublicDeclarationsHaveDocumentation` (Swift, proven in pomodoro at `.swift-format`, cronbar at `.swift-format`).
- **Menu-bar app with no Dock icon**: use SwiftUI `MenuBarExtra` and set `LSUIElement` to true in Info.plist. Tools: SwiftUI (Swift, proven in cronbar at `Sources/Cronbar/CronbarApp.swift` and `scripts/build-app.sh`).

## Swift concurrency and compiler

- **Strict compiler settings on every target**: define one `strictSettings` array and pass it to every target, tests included. It holds warnings as errors, strict memory safety and every Swift 7 upcoming feature. Tools: SwiftPM `swiftSettings` (Swift, proven in pomodoro at `Package.swift`, cronbar at `Package.swift`). Setup: `.treatAllWarnings(as: .error)`, `.strictMemorySafety()`, `ExistentialAny`, `InternalImportsByDefault`, `MemberImportVisibility`, `NonisolatedNonsendingByDefault`, `InferIsolatedConformances`, `ImmutableWeakCaptures`.
- **Migrate before you enforce**: run `swift package migrate --to-feature <features>` before turning on warnings as errors. Once errors stop the build, migrate aborts. Source: pomodoro/docs/research/swift-engineering-practices.md section 2.
- **Mutex for shared state, not locks or actors by default**: guard mutable state in `Sendable` classes with `Mutex` from Synchronization. It works from sync code such as XPC callbacks. Tools: `Synchronization.Mutex` (Swift, proven in pomodoro at `Sources/PomodoroCore/DaemonService.swift`, `Sources/PomodoroCore/FakeClock.swift`).
- **Keep blocking work off the main actor**: the `@MainActor @Observable` store runs `Process.waitUntilExit` inside `Task.detached` or a `@concurrent` function. Tools: Swift concurrency (Swift, proven in cronbar at `Sources/Cronbar/JobStore.swift`).
- **Mark unsafe C interop with `unsafe`**: strict memory safety forces an `unsafe` marker on pointer calls such as `readpassphrase`. Keep each one small and commented. Tools: SE-0458 (Swift, proven in pomodoro at `Sources/pomo/PomoCommand.swift`).
- **Load the concurrency skill**: agents slip on `Sendable` and isolation in Swift 6 strict mode. Tools: swift-concurrency skill (Swift, proven in cronbar at `docs/research/macos-swift-claude-tooling.md`), swift-lsp plugin (Swift, untried).

## Testing

- **Swift Testing, not XCTest**: use `@Test`, `#expect`, and `try #require` for preconditions. Use `@Test(arguments:)` instead of loops. Tools: Swift Testing (Swift, proven in pomodoro at `Tests/PomodoroCoreTests` and cronbar at `Tests/CronbarCoreTests`). Other stacks: pytest parametrize (Python, untried), Vitest `test.each` (TypeScript, untried), JUnit 5 `@ParameterizedTest` (Kotlin, untried). Setup: `just test` runs `swift test`.
- **Fake clock for time logic**: inject a clock protocol and move a `FakeClock` by hand to simulate time, sleep and wake. Never sleep in a test. Tools: `MonotonicClock` protocol plus `FakeClock` (Swift, proven in pomodoro at `Sources/PomodoroCore/FakeClock.swift`).
- **Seam around every outside process**: put a protocol or closure in the core for `launchctl`, HTTP, XPC and the host. Tests pass fakes that record calls. Tools: closure seam (Swift, proven in cronbar at `Sources/Cronbar/JobStore.swift`), transport protocol with in-process fake (Swift, proven in pomodoro at `Sources/PomodoroCore/InProcessTransport.swift`, `Tests/PomodoroCoreTests/FakeHTTP.swift`).
- **One test fixture for the daemon**: build one `Harness` struct that wires the service to a fake clock, fake host, fake HTTP and a temp directory. Each test starts from a fresh one. Tools: Swift Testing (Swift, proven in pomodoro at `Tests/PomodoroCoreTests/Harness.swift`).
- **Fixture files from real output**: capture real `launchctl print` output and real plists as files. Parse them in tests through `Bundle.module`. Tools: SwiftPM resources (Swift, proven in cronbar at `Package.swift` `resources: [.copy("Fixtures")]` and `Tests/CronbarCoreTests/Fixture.swift`).
- **Never call real system tools in unit tests**: results depend on the machine. Tag any such test `.tags(.integration)` and disable it in CI. Source: pomodoro/docs/research/swift-engineering-practices.md section 3.
- **Test the CLI through its library**: pass a `Console` struct of closures for files, password input, stdout and stderr. Tests drive `Pomo.run(args, client:, io:)` and check the exit code. Tools: Swift Testing (Swift, proven in pomodoro at `Sources/PomoCLI/Pomo.swift`, `Tests/PomoCLITests/PomoTests.swift`).
- **Lint scripts and plists in a check recipe**: shellcheck the install scripts and `plutil -lint` every plist and entitlements file. Tools: shellcheck and plutil (shell, proven in pomodoro at `Justfile` `check`).

## Linting and formatting

- **swift-format formats, SwiftLint lints**: use the toolchain's `swift format` as the only formatter. Add SwiftLint for smells. Never add nicklockwood/SwiftFormat too: two formatters fight. Tools: swift-format (Swift, proven in pomodoro and cronbar at `.swift-format`). SwiftLint (Swift, proven in pomodoro and cronbar at `.swiftlint.yml`). Other stacks: ktlint plus detekt (Kotlin, proven in questrade-cash-overlay at `config/detekt/detekt.yml`), oxlint (TypeScript, untried), ruff (Python, untried).
- **Every rule on, off only for contradictions**: set `opt_in_rules: [all]` and `strict: true`. If a rule contradicts another, disable it and name the conflict in a comment. Turn on every swift-format rule in `.swift-format`. Tools: SwiftLint (Swift, proven in pomodoro at `.swiftlint.yml`, cronbar at `.swiftlint.yml`). Setup: disable `contrasted_opening_brace`, `explicit_type_interface`, `explicit_enum_raw_value` and `pattern_matching_keywords`. Set `trailing_comma.mandatory_comma: true`. Exclude `Package.swift`.
- **Excluded identifiers carry a reason**: each name in `identifier_name.excluded` gets a comment, such as "a Codable case, so the name is on the wire". Tools: SwiftLint (Swift, proven in pomodoro at `.swiftlint.yml`).
- **Lint staged Swift in pre-commit**: run `swift format lint --strict` and `swiftlint lint --strict --quiet --force-exclude` on `{staged_files}`, in parallel. Tools: lefthook (Swift, proven in pomodoro at `lefthook.yml`, cronbar at `lefthook.yml`).

## CI

- **Match the local toolchain in CI**: swift-format output and compiler diagnostics change with the Xcode version. Run tests and swift-format on a macOS runner with the newest Xcode. Tools: GitHub Actions (Swift, proven in pomodoro at `.github/workflows/ci.yml` and cronbar at `.github/workflows/ci.yml`). Setup: see Open questions for the two ways to pick Xcode.
- **Keep swift-format on macOS**: on Linux, swift-format splits doc-comment sentences differently and fails clean code. Source: pomodoro/.github/workflows/ci.yml.
- **Run SwiftLint in its container on Linux**: SwiftLint is not on the macOS images, and Linux minutes are cheaper. Tools: `ghcr.io/realm/swiftlint:0.65.1` (Swift, proven in pomodoro and cronbar at `.github/workflows/ci.yml`). Setup: `swiftlint lint --strict --reporter github-actions-logging`.
- **Cache `.build` with content hashes**: key the cache on the Xcode build number and a hash of `Package.swift`, `Package.resolved`, `Sources/**` and `Tests/**`. Checkout gives every file a new mtime, so build with `-enable-incremental-file-hashing`. Tools: actions/cache (Swift, proven in pomodoro at `.github/workflows/ci.yml`). Setup: `swift test -Xswiftc -enable-incremental-file-hashing`.
- **Cancel stale PR runs only**: a new push cancels the PR's older run. Main runs always finish, so every merge gets a result. Tools: GitHub Actions `concurrency` (proven in pomodoro at `.github/workflows/ci.yml`).
- **Ask SwiftPM for paths**: Swift 6.4 moved products under `.build/out`. Use `swift build --show-bin-path` instead of a hard-coded path. Tools: SwiftPM (Swift, proven in pomodoro at `Justfile` and cronbar at `scripts/build-app.sh`).

## Signing and install

- **Stable signing identity for apps with privacy grants**: macOS ties Accessibility, Device Control and Calendar grants to the code signature. An ad-hoc signature changes every build and silently drops the grant. Use a self-signed "Code Signing" certificate or a free Personal Team identity. Tools: codesign (Swift, proven in pomodoro at `Justfile` `signing` variable and `README.md` "Signing identity"). Setup: `codesign --force --options runtime --timestamp=none --sign "<Name> Local Signing"`, then `codesign --verify --strict`.
- **Ad-hoc signing for apps with no grants**: Apple silicon refuses unsigned code, so sign with `-` at least. Tools: codesign (Swift, proven in cronbar at `scripts/build-app.sh`). Setup: `codesign --force --sign - --timestamp=none "$app"`.
- **Pick the identity with a just variable**: `just signing=local|apple|release build` maps to one identity name and errors on any other value. Tools: just (proven in pomodoro at `Justfile`).
- **Entitlements in the repo**: keep `App/<Name>.entitlements` and `App/Info.plist` as files and copy them into the bundle at build time. Tools: codesign `--entitlements` (proven in pomodoro at `App/Pomodoro.entitlements`, `Justfile` `app`).
- **Install script runs as root, build runs as you**: `just install` builds first, then runs only the copy step with sudo, so `.build` stays user-owned. The script refuses to run outside sudo or during a critical state. Tools: bash (proven in pomodoro at `scripts/install.sh`, `Justfile` `install`).
- **Wizard for permission panes**: a generated install wizard checks each privacy grant. If a grant is off, it opens that System Settings pane. Tools: `/wizard` skill (bash, proven in pomodoro at `scripts/install-wizard.sh`).
- **Document the Gatekeeper bypass**: the app is not notarized, so the README gives the "Open Anyway" steps per macOS version and an `xattr -dr com.apple.quarantine` one-liner. Tools: README (proven in cronbar at `README.md` "Install").
- **Open at Login on first run only**: register with `SMAppService.mainApp` once, record that in UserDefaults, then let the menu toggle decide. Tools: ServiceManagement (Swift, proven in cronbar at `Sources/CronbarCore/OpenAtLoginDefault.swift`).

## launchd

- **Daemon and relauncher as launchd jobs**: a root `LaunchDaemon` with `KeepAlive` and a `MachServices` entry owns state. A `LaunchAgent` with `KeepAlive`, `LimitLoadToSessionType: Aqua` and `ThrottleInterval: 2` restarts a killed app. Tools: launchd plists (proven in pomodoro at `launchd/local.pomodoro.daemon.plist`, `launchd/local.pomodoro.app.plist`).
- **Enable before bootstrap**: a job disabled earlier stays disabled across `bootstrap`. Run `launchctl enable` on both jobs first, and `bootout` old copies before an upgrade. Source: pomodoro/scripts/install.sh.
- **Use the modern launchctl verbs**: `bootstrap`, `bootout`, `kickstart` and `print` against `gui/$UID/<label>` or `system/<label>`. Parse `launchctl print` output from fixtures. Tools: launchctl (proven in cronbar at `README.md` "The menu", `Sources/CronbarCore/JobLoader.swift`).
- **Root-owned files for anything tamper-sensitive**: install helpers under `/Library/PrivilegedHelperTools`, plists under `/Library/Launch*` with `install -o root -g wheel`, and state under `/Library/Application Support/<Name>`. Source: pomodoro/scripts/install.sh.
- **Time with `mach_continuous_time`**: it keeps counting through sleep. Compare it to `mach_absolute_time` to detect sleep. Source: pomodoro/README.md "How it behaves".

## CLI companion

- **A CLI for agents and humans**: ship a small CLI next to the app that talks to the daemon over the same XPC Mach service. Every command takes `--json`. Exit codes are 0 success, 1 refused, 2 bad usage. Tools: Swift executable (proven in pomodoro at `Sources/PomoCLI/Pomo.swift`, `README.md` "pomo").
- **JSON output is stable**: encode with `.sortedKeys`, `.prettyPrinted` and ISO 8601 dates. Errors print `{"error": "..."}`. Tools: JSONEncoder (Swift, proven in pomodoro at `Sources/PomoCLI/Output.swift`).
- **A context command for planning**: one command returns everything an agent needs to decide, such as `pomo context --json`. Tools: pomodoro CLI (proven in pomodoro at `README.md` "pomo").
- **Ship a repo skill that drives the CLI**: `.claude/skills/<name>/SKILL.md` says which command to read first, a table of fields, how to pipe a JSON plan on stdin, and what each exit code means. It also names commands that do not exist by design, so agents stop looking. Tools: Claude Code skill (proven in pomodoro at `.claude/skills/plan-pomodoro/SKILL.md`).
- **Read secrets without echo**: password prompts use `readpassphrase` with `RPP_REQUIRE_TTY` and return nil without a terminal. Tools: Darwin (Swift, proven in pomodoro at `Sources/pomo/PomoCommand.swift`).

## Release

- **Bump the version in each app PR**: `feat` bumps the minor `CFBundleShortVersionString`, `fix` and `perf` bump the patch, `!` bumps major. Add 1 to `CFBundleVersion` whenever the short version changes. Skip for docs, chore, test, ci and style. Source: pomodoro/AGENTS.md.
- **Release on tag push**: a `v*` tag runs a workflow that tests, builds and publishes a zip with `gh release create --generate-notes`. Use the same runner and Xcode as CI, so the shipped binary is the one CI tested. Tools: GitHub Actions (proven in pomodoro at `.github/workflows/release.yml`, cronbar at `.github/workflows/release.yml`).
- **Tag must match Info.plist**: the package script refuses a tag that differs from `CFBundleShortVersionString`. Source: pomodoro/scripts/package-release.sh.
- **Checksums and attestation**: ship `SHA256SUMS` and attest it with `actions/attest`. Users check the zip with `shasum -a 256 -c` and `gh attestation verify`. Tools: actions/attest (proven in pomodoro at `.github/workflows/release.yml`).
- **Draft, then publish**: with immutable releases on, you cannot add assets after publishing. Create the release as a draft with `--verify-tag`, then flip `--draft=false`. Source: pomodoro/.github/workflows/release.yml.
- **Same signing certificate every release**: privacy grants are tied to the certificate, so import one `.p12` from CI secrets into a temp keychain. Source: pomodoro/.github/workflows/release.yml.
- **Zip with ditto, no extended attributes**: `ditto -c -k --norsrc --noextattr --keepParent` keeps `._` files out. Mirror the repo layout inside the zip so install scripts run unchanged. Source: pomodoro/scripts/package-release.sh.
- **Universal binary for apps other people install**: build with `--arch arm64 --arch x86_64`. Tools: SwiftPM (proven in cronbar at `scripts/build-app.sh`).

## Agent tooling

- **Apple docs through Sosumi or `.md` URLs**: developer.apple.com HTML needs JavaScript. Use the Sosumi plugin, or append `.md` to a docs URL. Source: cronbar/docs/research/macos-swift-claude-tooling.md section 2.
- **Screenshot menu-bar extras with Peekaboo**: `peekaboo menubar click <name>` opens a status item. `screencapture -x` captures silently. Tools: Peekaboo (untried), screencapture (untried). Source: cronbar/docs/research/macos-swift-claude-tooling.md section 4.
- **Keep research notes in the repo**: write tool and practice research to `docs/research/` with primary sources and a dated header. Tools: `/research` skill (proven in pomodoro at `docs/research/`, cronbar at `docs/research/`).

## Conflicts

Each conflict defaults to the newer repo's choice. The older choice stays in the note.

- **How CI picks Xcode**: pomodoro runs `macos-26` and selects the newest `/Applications/Xcode_*.app` with `xcode-select`, keying the cache on its build number. cronbar runs `xcode-27` with `DEVELOPER_DIR` pinned to Xcode 27.2. pomodoro's `ci.yml` is newer (2026-12-02 vs 2026-11-30). Default: pomodoro's newest-Xcode selection.
- **swift-format indent**: pomodoro uses 2 spaces (default). cronbar uses 4. pomodoro's `.swift-format` is newer (2026-12-02 vs 2026-11-30). Default: 2 spaces.
- **Renovate preset**: pomodoro writes `config:recommended` plus `minimumReleaseAge: "5 days"` inline. cronbar extends the shared `local>Fullchee/renovate-config` preset. pomodoro is newer (2026-12-02 vs 2026-11-29). Default: pomodoro's inline settings.
- **Block commits to main in hooks**: cronbar's lefthook blocks commit and push on `main` with scripts in `.lefthook/`. pomodoro's lefthook has no such guard. pomodoro's `lefthook.yml` is newer (2026-12-02 vs 2026-11-28). Default: no hook guard. The ruleset blocks pushes to `main`.
