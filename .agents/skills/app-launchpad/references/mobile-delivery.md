# iOS and Android app delivery

Use this path when building, updating, distributing, or operating an app that ships on iOS or Android. Follow the app's chosen toolchain. For Flutter, React Native, Expo, or another shared framework, use the project's build workflow and apply the platform checks to its resulting archive or bundle.

Run the [required mobile PR checks](mobile-checks.md) and use the [mobile runtime evidence](../../dt-obs/references/mobile.md) for distribution and rollout verification.

## Identify the project and release target

- For a new app, decide which platforms and OS versions to support and whether to use native or shared code. Get a primary journey running locally on each target before setting up store delivery. [Discovery and scope](discovery.md)
- Read the app's source, CI, store setup, and the applicable [repository skills](services.md#maintain-skills-on-every-update). Record the native project/workspace and scheme for iOS, or the Gradle module, product flavor, and build type for Android.
- Confirm the bundle ID or application ID, supported OS and device targets, test and production backends, store account, and release owner. Keep marketing versions and per-platform build counters explicit. Confirm the signing and upload identities under the [authority and secrets policy](safety.md).
- Keep the build reproducible from a known source commit with pinned tools and dependencies. Record actual build, test, upload, and recovery steps in the owning app's `skills/` and continuation records. Continue local work if signing, store access, or a release decision is pending.
- Check the SDK permissions and data collection against the app's approved privacy choices and store disclosures. Use scoped CI secrets for signing and upload. Limit their availability to trusted delivery jobs. [Apple app privacy details](https://developer.apple.com/app-store/app-privacy-details/), [Google Play Data safety](https://support.google.com/googleplay/android-developer/answer/10787469)

## Build and distribute iOS

1. Select the app's shared Xcode scheme and configuration on a macOS runner with its supported Xcode version. Confirm the bundle ID, entitlements, marketing version, and build number. Run the app's unit and UI checks on the selected simulator or device.
2. Archive the accepted source for distribution with the approved signing team and provisioning. Retain the archive, its dSYMs, test results, and the source and build identity. Use the project's authorized Xcode upload workflow or CI uploader. [Xcode distribution](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases/), [App Store Connect build uploads](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds)
3. Verify processing and tester availability in App Store Connect. Add the build to the approved TestFlight group, handle any required beta review, and install the processed build on a representative device. Record the exact build and tested journeys. [TestFlight overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/)
4. When production submission is authorized, select the checked App Store-eligible build and verify App Review and release status. Treat a build marked TestFlight Internal Only as eligible for internal testing. Verify an App Store-eligible candidate separately if that is the build you need to submit. Use phased updates where available and authorized. [Internal testing eligibility](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/), [Submit a build](https://developer.apple.com/help/app-store-connect/manage-builds/choose-a-build-to-submit), [Phased updates](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases)

For an Xcode workspace, take the paths, scheme, archive configuration, and simulator UDID from the app. Use `-project` for a standalone project. The archive step needs the project's distribution signing configuration. [Xcode command-line guide](https://developer.apple.com/library/archive/technotes/tn2339/_index.html)

```sh
xcodebuild -list -workspace "$IOS_WORKSPACE"
xcodebuild -workspace "$IOS_WORKSPACE" -scheme "$IOS_SCHEME" \
  -destination "platform=iOS Simulator,id=$IOS_SIMULATOR_UDID" test
xcodebuild -workspace "$IOS_WORKSPACE" -scheme "$IOS_SCHEME" \
  -configuration "$IOS_ARCHIVE_CONFIGURATION" -destination 'generic/platform=iOS' \
  -archivePath "$IOS_ARCHIVE_PATH" archive
```

## Build and distribute Android

1. Use the repository's Gradle wrapper and supported JDK and Android SDK. Confirm the application ID, `versionName`, `versionCode`, selected variant, and variant-specific backend. Run the project's lint and unit tasks and the relevant instrumented tests on an emulator or device. [Android build commands](https://developer.android.com/build/building-cmdline), [Android app versions](https://developer.android.com/studio/publish/versioning), [Command-line tests](https://developer.android.com/studio/test/command-line)
2. Produce the release Android App Bundle (`.aab`) for the approved variant. Sign the uploaded bundle with the upload key under Play App Signing. Record the uploaded version code, bundle digest, CI run, test results, and matching R8 mapping and native debug symbols where generated. [Android signing](https://developer.android.com/studio/publish/app-signing)
3. Upload to the approved internal or closed Play testing track. Verify the release is available to the intended test accounts. Install Play's delivered build and check its version code and signing identity when verifying installation and upgrade behavior. Use the checked bundle for promotion when the environment and configuration match. [Play release tracks](https://support.google.com/googleplay/android-developer/answer/9859348)
4. When authorized, complete review and publish to the intended production track and countries. Use a staged rollout for eligible updates. Record the set percentage and verify availability with an eligible device. [Play staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149)

For a Gradle app, select the exact task names from its modules and variants. Run the instrumented task with a compatible emulator or device attached. Build the signed bundle in the authorized signing context.

```sh
./gradlew tasks --all
./gradlew "$ANDROID_UNIT_TASK" "$ANDROID_LINT_TASK"
./gradlew "$ANDROID_INSTRUMENTED_TASK"
./gradlew "$ANDROID_RELEASE_BUNDLE_TASK"
```

## Verify installation, rollout, and recovery

- Check a clean install and an upgrade from a supported distributed build. Walk the primary journey and its applicable sign-in, permission, deep link, offline, and background/resume paths. Record OS, device model, emulator or physical device, installed version/build, backend, expected behavior, and actual result.
- Confirm current backend compatibility with supported installed versions before expanding distribution. If a different configuration requires a rebuild for production, record the new artifact and repeat affected acceptance checks on that build.
- Record CI and artifact evidence, store processing/review, tester installation, production rollout, and observed runtime health. A running staged or phased rollout needs the actual exposure and health evidence for its current cohort. Use the project's [evidence contract](evidence.md) and [observability guidance](observability.md) for its implemented signals.
- Set app-specific stop criteria for launch failures, crashes, Android ANRs, iOS hangs, critical journey errors, and backend regressions. During an incident, pause or halt distribution where supported, check the users and versions already exposed, and use approved backend or feature controls when they help. Prepare a fix with a new store build and repeat the affected checks. [App Store version recovery](https://developer.apple.com/help/app-store-connect/update-your-app/create-a-new-version), [Play rollout controls](https://support.google.com/googleplay/android-developer/answer/6346149)
- In the issue, PR, and [handoff](completion.md), link the source revision, CI run, app IDs and versions, test or release track, authorized rollout and actual checks. Record any pending store access, review, installation, or telemetry evidence with the next owner and action.
