# Embodied Scout PuppyPi Android

Capacitor 8.6.0 packages the Preact Connection screen. A separate Android WebView
loads the selected host's console at its own origin. The host still runs Python,
ROS/simulation and optional model workers. There is no embedded robot backend.

From the repository root on Linux x86-64 with Python 3.12+ and Node 22.12+:

```bash
make apk-setup   # Downloads local JDK/SDK; accepts Google's Android SDK licenses
make apk-doctor
make apk         # Tests, builds and verifies the debug-signed APK
```

Output: `dist/android/embodied-scout-debug.apk`, `.apk.sha256`, `.build.json`.
No URL or tunnel is required at build time. Install the APK, enter the host root
URL, then pair using the code printed by that running host. Android Back returns
to Connection. The console requests landscape orientation.

See [full setup, signing, runtime and acceptance](../docs/37-android-apk.md).
Use `build.env.example` as a reference; the script reads exported environment
variables, never automatically sources a shell file. Do not commit real secrets.
