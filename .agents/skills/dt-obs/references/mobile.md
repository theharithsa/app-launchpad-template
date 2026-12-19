# Dynatrace RUM for iOS and Android

Choose the supported RUM experience and SDK release in the target tenant. Inventory existing instrumentation before changing startup, networking, crashes or interaction capture. Configure each build variant with its approved app identity and backend. Use the vendor's client app configuration. Keep authenticated ingest tokens, symbol upload credentials and store credentials in trusted server or CI paths.

## Platform setup and synthetic journey

| Platform | Setup | Distribution and crash evidence |
| --- | --- | --- |
| iOS | In the selected Xcode target, use the tenant's supported iOS SDK integration, enable and verify the chosen startup, networking and crash capture, and record the bundle ID and build number. Apply the consent decision before collection and test a fresh install and upgrade. | Retain the dSYM for the exact Xcode archive. Check its UUID against the crash build. Send the symbols through the tenant's approved symbol upload workflow. Verify a readable controlled crash from the same internal/TestFlight build on the supported test device. |
| Android | Configure the supported Gradle plugin and runtime SDK in the shipping application module. Verify the SDK and app identity per variant and align networking instrumentation with the actual HTTP client. Apply consent before collection and test a fresh install and upgrade. | Retain the R8 mapping from the exact minified AAB. Verify association with the app/version/code in the approved symbol upload workflow. Test a controlled crash on an isolated test build, and verify readable frames and supported ANR signals. Retain native symbols where the application ships native code. |

For each platform, exercise synthetic startup, navigation, a representative authenticated action and its outbound API call, a controlled failure, sign-out, consent revocation and restart. Observe consent disabled, enabled and revoked. Use anonymous or approved pseudonymous identifiers and verify the prior user identity is cleared after sign-out. Keep bodies, access tokens, emails and form values out of events and screen labels. Record source SHA, build ID, environment, distribution track, simulator or device, timestamp window and the exact SDK versions.

## Verify the evidence

1. Keep CI build, track upload, processing, availability, install or upgrade, runtime execution and tenant visibility independently evidenced. Test real-device health and authentication as part of the app's authorized release.
2. Verify tenant-visible startup and screen actions, the synthetic request, latency or error, supported crash and hang/ANR events, and readable symbolicated output. Record the query, time window and selected app identity under [bounded verification](dql-verification.md). A controlled crash belongs to an isolated test app and device.
3. For a synthetic business action, find the actual backend request or trace and the durable response or write separately. Verify native action-to-trace navigation in the tenant and record SDK limitations. Only the backend can certify a committed outcome.
4. Report any missing device, distribution, tenant-searchability, consent, symbolication or linkage evidence and record the owner and next check. For a release, use [verification and recovery](verification.md).

[Dynatrace iOS RUM](https://docs.dynatrace.com/docs/observe/digital-experience/new-rum-experience/mobile-frontends/ios) · [Dynatrace Android RUM](https://docs.dynatrace.com/docs/observe/digital-experience/new-rum-experience/mobile-frontends/android) · [Dynatrace RUM API](https://docs.dynatrace.com/docs/dynatrace-api/configuration-api/rum)
