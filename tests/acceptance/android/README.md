# Installed Scout APK acceptance

Exercise the Android shell and a real hosted Scout deployment in a disposable
store. Use the current signed debug APK produced by
[`make apk`](../../../docs/37-android-apk.md). Record the artifact SHA-256,
package version, Android API, WebView provider/version, device type, host
profile and transport. Use the actual composition and Gazebo SDK path for the
camera and motion cases. Use a separate Android emulator or authorized phone.
An emulator can qualify shell behavior in its environment. Physical motion,
camera access on a phone and network measurements need their actual hardware.

| Case | Walk and evidence |
| --- | --- |
| D01 Installation and connection | Install the specific APK through ADB. Open the launcher, enter an invalid non-root address, verify the error and correct it. Open the actual operator URL, pair and return to Connection. Reopen the APK and verify only the expected host and browser session context persist. |
| D02 Back and task navigation | Drive → Observe → a tool → a dialog or focused input. Press Android Back and verify the keyboard/dialog, task, Drive and Connection transitions. Check that closing an overlay cannot stop a different task or revive an authority lease. |
| D03 Motion and lifecycle | Confirm decoded Gazebo JPEG identity and explicit Arm. Compare host command, original SDK zero acknowledgement and measured Gazebo movement. Exercise background/foreground, a held-input interruption and host recovery. An old command must not resume automatically. |
| D04 Native evidence transfer | Use the native file picker to choose a real image. Capture and export a real persisted record through Android's Save picker. Compare the saved bytes with the host evidence. Cancel both native pickers and confirm the surrounding app stays usable. |
| D05 Observer permissions | Use the intended HTTPS origin. Deny and subsequently grant the Android camera permission. Confirm the selected camera source, stopping on background and actual received frames. Run the physical-phone variation on its actual camera and WebView. |

When using the Android emulator over local HTTP, `10.0.2.2` addresses the
host loopback. A localhost-only Scout test port can serve D01–D04 without
an external tunnel. See the
[Android emulator networking guide](https://developer.android.com/studio/run/emulator-networking-address).
Use Android input and native screenshots throughout and retain the test
APK, host traces and first divergence. The screenshot, selected UI state
and persisted evidence answer different parts of the test.

For the installed connection and Back walk, point the runner at an already
booted disposable device and the private pairing-code file from the test
deployment. Use an unused output directory.

```bash
python3 tests/acceptance/android/connection.py \
  --adb .toolchains/android-sdk/platform-tools/adb --serial emulator-5570 \
  --apk dist/android/embodied-scout-debug.apk --server http://10.0.2.2:18671 \
  --pairing-code-file runs/android-native-acceptance/test-pairing.txt \
  --output runs/android-native-acceptance/connection-walk
```

To start and tear down the test deployment around the same walk, run the
single-robot Compose acceptance entry point with a booted emulator. This uses
the ordinary Scout, Admin, Gazebo and joystick-autogait SDK services. It
copies the pairing code into a private file for the Android interaction and
retains the run results under `runs/acceptance-compose-*`.

The launcher checks the selected ADB serial, `sys.boot_completed`, Package
Manager, Activity Manager and the active WebView before starting Compose. With the same environment, run
`python3 tests/acceptance/android/device.py` to check readiness alone. The
matrix records a missing, offline, unauthorized or still-booting device
as `BLOCKED`, with a reason for the selected serial.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 \
SCOUT_OPERATOR_PORT=18671 SCOUT_ADMIN_PORT=18672 \
SCOUT_ANDROID_ADB="$PWD/.toolchains/android-sdk/platform-tools/adb" \
SCOUT_ANDROID_SERIAL=emulator-5570 \
SCOUT_ANDROID_APK="$PWD/dist/android/embodied-scout-debug.apk" \
bash tests/acceptance/compose/run.sh android-connection
```

The connection walk exercises D01 and the disarmed dialog and workspace
portion of D02. It checks the live Gazebo source before returning to the
saved launcher origin, then relaunches the installed package and opens the
paired console again. The report records the Android build, WebView,
installed package version, exact APK hash and native screenshot hashes.
The matrix rechecks the installed APK hash and all seven screen captures
when it verifies a recorded pass. Each accessibility read uses a fresh
dump. The walk removes its own dump from the selected Android device.

## USB-connected Android device

For D01 and the hosted part of D02, a USB-connected test phone can use
Android's reverse port forwarding to reach the same loopback-only Compose
service. Select the authorized device by its exact ADB serial. Use a fresh
device port and check `reverse --list` before the walk. The command uses
`--no-rebind` to preserve any existing mapping. The scoped cleanup removes
only the mapping created here. [Android WebView reverse forwarding](https://developer.android.com/develop/ui/views/layout/webapps/access-local-server#adb-reverse)

```bash
(
  set -e
  scout_adb="$PWD/.toolchains/android-sdk/platform-tools/adb"
  scout_test_serial='<authorized-device-serial>'
  "$scout_adb" -s "$scout_test_serial" reverse --list
  "$scout_adb" -s "$scout_test_serial" reverse --no-rebind tcp:18671 tcp:18671
  trap '"$scout_adb" -s "$scout_test_serial" reverse --remove tcp:18671' EXIT

  SCOUT_BUILD_GAZEBO_RUNTIME=1 \
  SCOUT_OPERATOR_PORT=18671 SCOUT_ADMIN_PORT=18672 \
  SCOUT_ANDROID_ADB="$scout_adb" SCOUT_ANDROID_SERIAL="$scout_test_serial" \
  SCOUT_ANDROID_APK="$PWD/dist/android/embodied-scout-debug.apk" \
  SCOUT_ANDROID_SERVER=http://127.0.0.1:18671 \
  bash tests/acceptance/compose/run.sh android-connection
)
```

Keep the selected phone for the manual motion, picker and camera walks
above. D05 uses its intended HTTPS origin. Record USB transport for the
connection walk and retain separate evidence for any LAN or tunnel trial.
