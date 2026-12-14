# Archived acceptance evidence

These are historical results referenced from the Android, fleet, observation
and mapping reports. A clean checkout previously lost the links to the
local runs. The reports now point here. Source paths inside the results
describe the original lab environment.

The [manifest](manifest.json) maps every published file back to its run
and records both the original and stored SHA-256. Four files have disclosed
changes. The two ARTDECO harnesses now refer to an environment variable
for pairing. The two logs omit a pairing code and an ADB public key.
The scripts are historical records with the import paths and line numbers
of their experiments. They are not live launchers for the current system.

Large tracking results and two whitespace-sensitive emulator logs use
lossless gzip. For example, from this directory, read the exact browser
result with `gzip -dc tracking/tracking-0f8f7dfc98fa/browser/result.json.gz`.
A zero-length WebView log records an empty result. It is not a success.
The two directory links point to the saved JSON measurements from those
runs. No video, session storage, model weights or robot recordings are
included. These records cover the original environments only.
