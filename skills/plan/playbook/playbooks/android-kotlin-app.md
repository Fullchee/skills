# Android Kotlin app

Practices for a sideloaded Kotlin Android app, harvested from questrade-cash-overlay (an accessibility overlay) and android-webpage-wrapper (one WebView app per site).

## Gradle setup

- **Gradle wrapper and Kotlin DSL**: commit `gradlew`, `gradle/wrapper/` and `*.gradle.kts` files. Every machine then builds with the same Gradle. Tools: Gradle (Kotlin, proven in questrade-cash-overlay at `gradle/wrapper/gradle-wrapper.properties` and android-webpage-wrapper at `gradle/wrapper/gradle-wrapper.properties`).
- **Version catalog**: keep every library and plugin version in `gradle/libs.versions.toml`. Apply plugins with `alias(libs.plugins.x) apply false` at the root. Renovate reads the catalog. Tools: Gradle version catalog (Kotlin, proven in questrade-cash-overlay at `gradle/libs.versions.toml`).
- **Central repositories only**: set `repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)` with `google()` and `mavenCentral()`. No module adds its own repository. Tools: Gradle (Kotlin, proven in questrade-cash-overlay at `settings.gradle.kts` and android-webpage-wrapper at `settings.gradle.kts`).
- **Gradle owns the JDK**: set `kotlin { jvmToolchain(21) }` in each module and add the foojay resolver plugin. Gradle then downloads JDK 21 on a machine without it. Pin the daemon JDK with `./gradlew updateDaemonJvm`. Tools: foojay-resolver-convention (Kotlin, proven in questrade-cash-overlay at `settings.gradle.kts`, `gradle/gradle-daemon-jvm.properties`).
- **Fast Gradle by default**: turn on the Gradle cache for build setup, the build cache and parallel builds. The build cache lives in `~/.gradle`, so every worktree reuses earlier outputs. Tools: Gradle (Kotlin, proven in questrade-cash-overlay at `gradle.properties`). Setup: `org.gradle.configuration-cache=true`, `org.gradle.caching=true`, `org.gradle.parallel=true`.
- **Latest compileSdk and targetSdk, minSdk from the real phone**: target the newest SDK. Set `minSdk` to the Android version of the oldest phone you install on. Tools: Android Gradle Plugin (Kotlin, proven in questrade-cash-overlay at `app/build.gradle.kts` with minSdk 34, android-webpage-wrapper at `app/build.gradle.kts` with minSdk 29).
- **Product flavors for many small apps from one codebase**: give each flavor its own `applicationId`, `app_name` and `buildConfigField`. Put a flavor's icon in `app/src/<flavor>/res/`. Name each APK after its flavor with `androidComponents.onVariants`. Tools: Android Gradle Plugin (Kotlin, proven in android-webpage-wrapper at `app/build.gradle.kts`).
- **Never change a shipped applicationId**: the phone treats a new ID as a new app, so cookies, logins and data are lost. Leave a comment on the line. Source: android-webpage-wrapper/README.md "Add a site", android-webpage-wrapper/app/build.gradle.kts.

## Overlays and permissions

- **Accessibility overlay instead of SYSTEM_ALERT_WINDOW**: an `AccessibilityService` can read another app's view tree and draw a `TYPE_ACCESSIBILITY_OVERLAY` window. Use `FLAG_NOT_FOCUSABLE` and `FLAG_NOT_TOUCHABLE` so the overlay never blocks the app below it. Tools: AccessibilityService (Kotlin, proven in questrade-cash-overlay at `app/src/main/kotlin/com/fullchee/questradecashoverlay/overlay/CashOverlayService.kt`).
- **Scope the service to one package**: set `android:packageNames` and only the event types you need in the service XML. Keep the service `exported="false"` with `BIND_ACCESSIBILITY_SERVICE`. Tools: Android manifest (proven in questrade-cash-overlay at `app/src/main/res/xml/cash_overlay_service.xml`, `app/src/main/AndroidManifest.xml`).
- **Spike the view tree first**: dump the target screen with `adb shell uiautomator dump` before you build the parser. Write the result to `docs/spike/` and save the dump as a test fixture with fake values. Tools: uiautomator (proven in questrade-cash-overlay at `docs/spike/0-questrade-view-tree.md`).
- **Hide the overlay on any failure**: catch errors in the service and hide the overlay. A crash stops the service, and the user must turn it on again in Settings. Source: questrade-cash-overlay git log "fix: hide the overlay instead of crashing the service on any failure" (2026-11-18).
- **Onboarding screen that checks each setting**: list each setup step, check it with a real API and open the right Settings screen with an intent. Steps cover restricted settings for sideloaded apps, accessibility, notifications, battery and OEM autostart. Tools: Settings intents (Kotlin, proven in questrade-cash-overlay at `app/src/main/kotlin/com/fullchee/questradecashoverlay/onboarding/SetupChecks.kt`, `SettingsIntents.kt`).
- **Sideloaded apps need restricted settings**: Android blocks a sideloaded app's accessibility service until the user allows restricted settings in App info. Send the user to App info first. Source: questrade-cash-overlay/app/src/main/kotlin/com/fullchee/questradecashoverlay/onboarding/SetupChecks.kt.
- **Show OEM steps on that OEM only**: detect the Xiaomi autostart screen with `resolveActivity` and skip the step on other phones. Declare the package in `<queries>`, or package visibility hides it. Tools: PackageManager (Kotlin, proven in questrade-cash-overlay at `app/src/main/AndroidManifest.xml`, `onboarding/SetupChecks.kt`).
- **No backups for encrypted data**: set `allowBackup="false"` and `dataExtractionRules`. A restored file is useless without the Keystore key that encrypted it. Tools: Android manifest (proven in questrade-cash-overlay at `app/src/main/AndroidManifest.xml`, android-webpage-wrapper at `app/src/main/AndroidManifest.xml`).
- **Secrets in DataStore plus Tink**: encrypt tokens with Tink keys held in the Android Keystore. Tools: DataStore and Tink (Kotlin, proven in questrade-cash-overlay at `app/src/main/kotlin/com/fullchee/questradecashoverlay/logins/EncryptedLogins.kt`).
- **Start WorkManager yourself**: if the `Application` starts WorkManager, remove `WorkManagerInitializer` from the startup provider in the manifest. Tools: WorkManager (Kotlin, proven in questrade-cash-overlay at `app/src/main/AndroidManifest.xml`).
- **WebView allowlist by exact host or subdomain**: allow only `https`, then match `host == domain` or `host.endsWith(".domain")`. A lookalike such as `evil-google.com` never matches. Block everything else in `shouldOverrideUrlLoading`. Tools: WebViewClient (Kotlin, proven in android-webpage-wrapper at `app/src/main/kotlin/com/fullchee/webwrapper/Allowlist.kt`).
- **Edge to edge with insets**: target SDK 35 and up draws edge to edge. Pad a plain container by the system bar insets, since WebView ignores its own padding. Tools: WindowInsets (Kotlin, proven in android-webpage-wrapper at `app/src/main/kotlin/com/fullchee/webwrapper/MainActivity.kt`).
- **Predictive back**: set `enableOnBackInvokedCallback="true"` and register an `OnBackInvokedCallback`. Tools: OnBackInvokedDispatcher (Kotlin, proven in android-webpage-wrapper at `app/src/main/kotlin/com/fullchee/webwrapper/MainActivity.kt`).

## Testing

- **JVM unit tests first**: test logic and parsing with JUnit on the JVM. Keep Android types out of pure logic so it needs no Robolectric. Tools: JUnit 4 (Kotlin, proven in android-webpage-wrapper at `app/src/test/kotlin/com/fullchee/webwrapper/AllowlistTest.kt`, questrade-cash-overlay at `app/src/test/kotlin`). Other stacks: Swift Testing (Swift, proven in pomodoro), Vitest (TypeScript, untried), pytest (Python, untried).
- **Robolectric for Android APIs**: test accessibility parsing, onboarding checks and Compose screens on the JVM with Robolectric. Set `unitTests.isIncludeAndroidResources = true` and pin the SDK in `robolectric.properties`. Tools: Robolectric (Kotlin, proven in questrade-cash-overlay at `app/build.gradle.kts`, `app/src/test/resources/robolectric.properties`).
- **View-tree fixtures from real dumps**: rebuild a `uiautomator dump` XML file as an `AccessibilityNodeInfo` tree in tests. Parser tests then run against the real screen shape. Tools: Robolectric shadows (Kotlin, proven in questrade-cash-overlay at `app/src/test/kotlin/com/fullchee/questradecashoverlay/overlay/ViewTreeFixture.kt`, `app/src/test/resources/questrade/`).
- **Fake HTTP with MockWebServer**: point the API client at MockWebServer and assert on the requests. Tools: OkHttp MockWebServer (Kotlin, proven in questrade-cash-overlay at `gradle/libs.versions.toml`, `app/src/test/kotlin/com/fullchee/questradecashoverlay/questrade/QuestradeClientTest.kt`).
- **Test workers and coroutines with their test libraries**: use `work-testing` for WorkManager and `kotlinx-coroutines-test` for suspend code. Wait for the state you expect instead of racing a status. Tools: work-testing and kotlinx-coroutines-test (Kotlin, proven in questrade-cash-overlay at `app/build.gradle.kts`). Source: questrade-cash-overlay git log "test(logins): wait for the account index instead of racing the OK status".
- **Test security rules by attack**: write one test per bypass, such as lookalike domains, `http`, `intent://`, `mailto:` and malformed URLs. Tools: JUnit (Kotlin, proven in android-webpage-wrapper at `app/src/test/kotlin/com/fullchee/webwrapper/AllowlistTest.kt`).
- **Flavor tests run once per flavor**: `./gradlew testDebugUnitTest` runs each test against each flavor's `BuildConfig`. Source: android-webpage-wrapper/README.md "Test".

## Linting

- **ktlint for format, detekt for smells, Android lint for the platform**: run all three in `just test` and CI. Tools: ktlint Gradle plugin and detekt (Kotlin, proven in questrade-cash-overlay at `app/build.gradle.kts`, `config/detekt/detekt.yml`). Other stacks: swift-format plus SwiftLint (Swift, proven in pomodoro), oxlint (TypeScript, untried), ruff (Python, untried). Setup: `./gradlew ktlintCheck detekt lint`.
- **detekt overrides only**: set `buildUponDefaultConfig = true` and list only overrides, each with a reason. Turn off `MaxLineLength` because ktlint owns formatting. Tools: detekt (Kotlin, proven in questrade-cash-overlay at `config/detekt/detekt.yml`).
- **Compose naming exceptions in one place**: set `ktlint_code_style = android_studio` in `.editorconfig`. Ignore function naming for `@Composable` in both ktlint and detekt. Tools: ktlint and detekt (Kotlin, proven in questrade-cash-overlay at `.editorconfig`, `config/detekt/detekt.yml`).
- **Custom lint check for project rules**: put a `lint-checks` module with a `Detector` and an `IssueRegistry`, and wire it in with `lintChecks(project(":lint-checks"))`. Test it with `lint-tests`. Tools: Android lint API (Kotlin, proven in questrade-cash-overlay at `lint-checks/src/main/kotlin/com/fullchee/questradecashoverlay/lint/HardcodedUiTextDetector.kt`).
- **Fail on hard-coded UI text and missing translations**: the custom check flags literal text in `Text()` and notification builders. `error += "MissingTranslation"` fails the build on a missing string in the second language. Tools: Android lint (Kotlin, proven in questrade-cash-overlay at `app/build.gradle.kts`).

## CI

- **Separate lint, test and secrets jobs**: each job sets up Temurin 21 and `gradle/actions/setup-gradle`, then runs one Gradle command. Cancel older runs on the same ref. Tools: GitHub Actions (Kotlin, proven in questrade-cash-overlay at `.github/workflows/ci.yml`).
- **Pin actions by commit SHA**: write `uses: owner/action@<sha> # vX.Y.Z` so Renovate can bump both. Set `permissions: contents: read`. Tools: GitHub Actions (proven in questrade-cash-overlay at `.github/workflows/ci.yml`).

## Dependencies

- **Hold JDK at 21**: AGP and Robolectric run on JDK 21, and JDK 25 is too new for them. Block JDK 22 and up in Renovate. Tools: Renovate `allowedVersions` (proven in questrade-cash-overlay at `renovate.json`).
- **Update AGP and lint together**: lint's version is always AGP's plus 23. Group `com.android.application` and `com.android.tools.lint:*` in one Renovate group. Tools: Renovate `groupName` (proven in questrade-cash-overlay at `renovate.json`).
- **Pin non-Gradle tools with mise**: Gradle pins Java and itself. mise pins `just` and `betterleaks` for laptops and CI. Tools: mise (proven in questrade-cash-overlay at `mise.toml`).

## Emulator and device

- **One recipe to boot, install and launch**: `just emulator` boots the AVD, waits for `sys.boot_completed`, installs the debug APK and starts the main activity. If an emulator already runs, it skips the boot step. `AVD=<name>` picks another emulator. Tools: just and adb (proven in questrade-cash-overlay at `Justfile`).
- **One recipe for the USB phone**: `just phone` runs `adb -d install -r` and `am start`. Tools: just and adb (proven in questrade-cash-overlay at `Justfile`).
- **Install one flavor on a device**: `./gradlew install<Flavor>Debug`. Tools: Gradle (proven in android-webpage-wrapper at `README.md` "Commands").

## Signing and release

- **Keystore outside the repo**: read the keystore path and passwords from `~/.gradle/gradle.properties` through `providers.gradleProperty`. A lost keystore forces every user to uninstall before an update, so back it up. Tools: Gradle `signingConfigs` (Kotlin, proven in questrade-cash-overlay at `app/build.gradle.kts`, `README.md` "Release").
- **Publish APKs as GitHub releases**: build, then `gh release create` with the APK attached. The phone downloads from `releases/latest/download/<name>.apk`. Tools: gh (proven in questrade-cash-overlay at `Justfile` `release`, android-webpage-wrapper at `mise-tasks/build`).
- **Refuse to release a dirty tree**: a release tag names a commit, so uncommitted changes ship under the wrong one. If `git status --porcelain` prints anything, the script exits. Source: android-webpage-wrapper/mise-tasks/build.
- **Use the personal gh account for releases**: prefix `gh` with `GH_TOKEN=$(gh auth token --user Fullchee)`. The active account is often the work one. Source: questrade-cash-overlay/Justfile, android-webpage-wrapper/mise-tasks/build.

## Agent files

- **Intent and plan docs**: write scope in `docs/intent/<app>.md` and steps in `docs/plan.md` with one GitHub issue per step. AGENTS.md links both in its first paragraph. Source: questrade-cash-overlay/AGENTS.md, android-webpage-wrapper/docs/intent/webpage-wrapper.md.
- **Check risks early in the plan**: list the risks that can kill the design, with the fallback for each, and test the riskiest one as step 0. Source: questrade-cash-overlay/docs/plan.md "Risks, checked early".

## Conflicts

Each conflict defaults to the newer repo's choice. The older choice stays in the note.

- **JDK version**: questrade-cash-overlay holds JDK 21 through a Gradle toolchain and blocks newer JDKs in Renovate. android-webpage-wrapper pins `temurin-25` in mise and says 21 or newer works. android-webpage-wrapper is newer (2026-11-22 vs 2026-11-20). It has no Robolectric, which is why it can run 25. Default: JDK 25 through mise. Hold JDK 21 only when Robolectric is in use.
- **Release build and tag**: questrade-cash-overlay ships a signed release APK tagged `v<versionName>` through `just release`. android-webpage-wrapper ships debug APKs tagged by date and time through `mise run build`. android-webpage-wrapper is newer. Default: android-webpage-wrapper's date-tagged APKs from `mise run build`.
- **Task runner**: questrade-cash-overlay uses a `Justfile`. android-webpage-wrapper uses `mise-tasks/`. android-webpage-wrapper is newer. Default: `mise-tasks/`.
- **Git hooks**: questrade-cash-overlay runs `just test leaks` in `.githooks/pre-push` through `core.hooksPath`. The Swift repos and android-webpage-wrapper use lefthook. Default: lefthook, as `every-project.md` says.
- **Finishing work**: questrade-cash-overlay/AGENTS.md says to merge into `main` and push `main`. android-webpage-wrapper's lefthook blocks pushes to `main`. android-webpage-wrapper is newer (2026-11-22 vs 2026-11-20). Default: open a PR. Never push to `main`.
- **Dependency versions**: questrade-cash-overlay uses a version catalog. android-webpage-wrapper writes versions inline in `build.gradle.kts` and has no Renovate file. Default: versions inline in `build.gradle.kts`.
