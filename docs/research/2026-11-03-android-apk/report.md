# Android packaging execution record

Date: 2026-11-03. **APK build PASS; Android runtime and physical-phone gates
UNVERIFIED.** This report does not promote the full mobile acceptance contract.

## Delivered artifact and trace

Requirement: install an app first, enter/change the host/tunnel URL later, and
provide a complete repeatable build configuration. The implemented route is:

`make apk-setup` → real pinned JDK/SDK → `make apk` → actual Capacitor CLI and
Android Gradle wrapper → Java tests/assembly → `apksigner` verification → debug APK.

At runtime the packaged Preact screen calls the original Capacitor plugin bridge
and the project `ScoutHostPlugin`. `ServerAddress` validates a root origin.
`ConsoleActivity` loads that host in a separate WebView without a Capacitor
bridge. The existing host UI handles pairing and same-origin API/WebSocket
requests. Android adapters supply selected-file upload, bounded Save-document
export and lifecycle transitions. The final runtime chain is **implemented but
not established by an Android end-to-end run** in this record.

Actual APK: `dist/android/embodied-scout-debug.apk`, approximately 3.9 MiB.
SHA-256: `76e23d0bffd9a1a8b44fe6534494b8c6b0fd2e90bee4336c2c3c886e9d4e3555`.
Package `io.embodiedscout.puppypi`, version `0.1.0` / code `1`, min API 24,
target API 36. APK signature verification passed with the development Android
signer. This is not a production-signed release or a Play Store publication.

The [build evidence](build-evidence.json) records the exact APK, source hashes,
SDK revisions, signer and dirty worktree status. [Source provenance](sources.json)
identifies the actual upstream checkout/materials. The source tree was modified
while implementing this feature; the old Git HEAD alone is not the complete
build source. Inspect the per-file hashes rather than assuming a clean tag.

## Results by evidence dimension

| Gate | Actual result | Scope |
| --- | --- | --- |
| Source/framework fidelity | PASS for packaging | Capacitor 8.6.0 source cloned/inspected; original CLI, BridgeActivity/plugin and AndroidX WebKit executed/compiled, not reimplemented |
| Setup/build | PASS | Local JDK/SDK setup, locked npm install, TypeScript/Vite, Gradle, signed APK, aapt/apksigner |
| URL/origin Java tests | PASS: 3 test methods | Allowed origins, normalization, unsafe/ambiguous URLs and origin separation |
| Python suite | PASS: 184 tests | Existing synthetic/mock software suite, no real robot/model |
| Existing browser suite + native export regression | PASS: 20 tests | Synthetic host, real ZIP bytes, explicit injected native-export rejection with no browser substitute |
| Launcher browser inspection | PASS | 1440×900, 900×420 and 412×915; no horizontal overflow; browser-only Connect explicitly reports preview status |
| Release missing-key failure | PASS | All four missing signing variables rejected before assembly |
| Emulator installation/launch | UNVERIFIED | Android boot did not reach usable package/activity services; install timed out |
| Native pairing, camera, upload/Save dialogs and lifecycle | UNVERIFIED | Implemented, not exercised on a usable Android runtime |
| Physical phone, tunnel latency, robot, inference | NOT RUN | No physical-device or AI qualification follows from packaging |

The native export browser regression deliberately injects a test bridge to
verify the web-side byte transport/error behavior. It is **not** evidence that
Android's actual Save picker wrote a file. Likewise, a Java unit test of origin
validation is not an Android WebView authentication test.

The production host must rebuild its current frontend (`make app-build`) for the
native export helper. Older host code that bypasses it fails visibly. Existing
browser HTTP downloads remain browser-owned; the native path admits one transfer
and limits its streamed body and Save payload to 16 MiB. No offline motion queue
or API cache was introduced.

## Screenshots: actual Chromium launcher, not Android screenshots

The following are rendered from the packaged launcher's built Vite assets. They
show the new Connection screen; they are neither generated design illustrations
nor evidence of installation in Android. The remote console remains the existing
host-served application.

![Connection screen, landscape browser viewport](connection-landscape.png)

![Connection screen, desktop browser viewport](connection-desktop.png)

[Portrait viewport screenshot](connection-portrait.png).

## Preserved failures and environment

The new export test passed alone but initially failed within the shared browser
suite: the earlier test had already populated the demo library, so its empty-state
button no longer existed. The regression now explicitly seeds through the
synthetic-only API and checks the precise already-populated rejection before
checking real export bytes. The failed full-run log is preserved as
`browser-tests-shared-fixture-failure.log`; the final complete run passed 20/20.


The first Gradle invocation found Java 21 runtime but no `javac`; its unit-test
compile task failed with `JAVA_COMPILER` missing. `gradle-first.log` retains that
failure. The setup script now installs checksum-verified Temurin JDK 21.0.13+9 in
`.toolchains/`, and the actual subsequent assembly passed. System Java was not
replaced. Framework dependencies, SDK and wrapper remain separate from the
project's Python/model environments.

An actual Google APIs API 35 x86_64 revision 9 emulator was downloaded and started
as `scout-apk-probe`, serial `emulator-5568`, with `-accel off -gpu swiftshader`,
2 vCPUs and requested 2048 MiB RAM (the emulator raised it to 2560 MiB). The user
cannot access `/dev/kvm`; the log explicitly records that. Software boot did not
reach a usable PackageManager/ActivityManager during the probe; `sys.boot_completed`
was not observed. A bounded 30-second APK install attempt exited 124. There was
no app launch and no evidence of an APK crash. Lack of KVM is an observed runtime
constraint, not a proved diagnosis of every boot issue. See
[probe record](android-probe.json) and raw logs in
`runs/android-apk-2026-11-03/`.

The owned emulator was stopped using its exact serial; its process exited.
Disposable preview/test servers were stopped. No Docker container, paid API,
GPU model worker or robot was started. JDK/SDK build components and Gradle/npm
caches remain intentionally available for the user's repeat builds. Optional
emulator/system-image/AVD probe assets are removed after preserving their logs.

## Reproduction and next acceptance

Use [the complete commands/configuration](../../37-android-apk.md). Raw logs live
under `runs/android-apk-2026-11-03/`: setup, build, Java/Python/browser checks,
launcher capture script and emulator logs. [Artifact hashes](artifact-hashes.json)
identify retained material and diagnostic outputs. The APK/build manifest are
ignored build outputs; do not commit signing keys or binaries to the repository.

Next, install this exact artifact on an authorized usable Android device. Against
the disposable synthetic host, exercise URL persistence/change, pairing,
authenticated camera/HTTP/WebSocket, explicit Arm/Stop, upload, actual saved ZIP/
JSON bytes, native-dialog cancellation, background/lock, Back and disconnect.
Only then measure the intended phone/tunnel/host/ROS/Gazebo route. Preserve all
existing method, quality and physical gates; do not transfer browser timing or
simulator qualifications to the phone.
