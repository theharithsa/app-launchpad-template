# Required mobile PR verification

Start with [mobile delivery](mobile-delivery.md). Inspect the shipped variants and toolchain before enabling branch checks. Use the matching [observability workflow](../../dt-obs/references/mobile.md) for runtime evidence.

## Android

For every PR targeting the release branch, build a debug APK and an unsigned minified release AAB, run release lint and JVM tests, and exercise isolated emulator journeys as separate required status checks. Include dependency, docs and fork changes. Run pull request code with read-only permissions on a disposable runner, without signing credentials, store access or production backends.

In a generated repository that ships Android, copy the [workflow](https://github.com/theharithsa/app-launchpad-template/blob/main/examples/android/android-pr.yml) to `.github/workflows/android-pr.yml` and the [configuration](https://github.com/theharithsa/app-launchpad-template/blob/main/examples/android/android-pr.json) to `.github/android-pr.json`. Reuse `scripts/android_pr.py` from the template. Discover the Gradle wrapper, module, JDK, Android SDK, build tools, shipping debug and release variants, and actual output paths. The example uses a standalone Android application module. For Flutter, React Native and Expo, install their pinned tooling and route their native tasks and test reports into the equivalent checks. Make all shipping setups identifiable and verify the actual variant the store receives.

Register one real synthetic emulator test for each journey: launch, navigation, create/edit/save/reopen, denied or invalid input, and offline recovery. Bind external services to isolated fixtures. The check rejects empty or missing outputs, error severity in release lint, skipped or failed tests, missing required emulator test names, signed release bundles and missing mapping files. Review the assertions and fixtures on the PR and keep raw credentials or customer data out of reports. Retain the safe check receipt with the tested revision.

Run the workflow on a checked candidate and on isolated negative candidates for compile, lint, tests, absent emulator flows and missing skill edits. Require the five actual check contexts and the skill check from their actual Actions app, plus all existing security checks. Use the [ruleset guide](https://github.com/theharithsa/app-launchpad-template/blob/main/docs/repository-ruleset.md) and verify branch rules read back on GitHub before calling a repo adopted. Leave stricter rules in place. Run the checks on a new candidate after any changed source or rule.

## iOS

On a macOS runner that has the approved Xcode version, build the app and run its unit and UI suites on the selected simulator. Use a shared scheme, pinned dependencies and a build that can run without distribution credentials. For XCTest, retain and inspect the `.xcresult` for the same launch, navigation, committed journey, denial and recovery outcomes. Fail if expected tests are missing or skipped. Require the actual iOS checks via the app's branch rules and verify a failing candidate is blocked. Follow the [TestFlight](mobile-delivery.md#build-and-distribute-ios) and [Android rollout](mobile-delivery.md#build-and-distribute-android) procedures for signed builds, device acceptance, symbolication and promotion.

[Android command-line builds](https://developer.android.com/build/building-cmdline) · [Android instrumented tests](https://developer.android.com/training/testing/instrumented-tests) · [Apple Testing in Xcode](https://developer.apple.com/documentation/xcode/testing-your-apps-in-xcode)
