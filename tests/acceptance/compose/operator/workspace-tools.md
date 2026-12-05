# Workspace tools on a narrow single-robot console

Pair in the single-robot Compose app at 900 × 420 and 667 × 375, using
touch input. Start on the live Gazebo camera, then open Compare objects.
Look at the entire Observe tool navigation before touching another tab.
Check whether each action is fully visible and touchable, or available
through the existing native select when the header is too narrow.

Open Phone camera, return through Camera, then visit the Mission and
Memory tool groups. Verify the full label of the selected option fits,
the groups expose every tool and STOP remains visible. Return to Drive
and check the camera advances on the original session while Drive remains
disarmed. Save browser screenshots and the first clipped control.

On the fresh Gazebo console, expand Evidence notebook with the library
empty. The help text should describe the two available ways to register
references and should offer scripted demo data only in its explicit
synthetic profile. Independently check that an authenticated request to
load demo data on the Gazebo deployment is rejected and that the library
stays unchanged. Preserve the visible text and real response.

For the separate scripted demo parity check, start the supported local
synthetic console with an empty disposable library. Open the notebook,
load demo data through the visible action and reopen the page. The three
reference objects and their checklist report should persist, and the
observations should identify their scripted source. An immediate second
load request should leave the three objects as they were. This variant
verifies the explicit demo workflow in its own profile.

The baseline in `runs/acceptance-compose-beeae1ad10f7/` suggested
loading demo data at both viewport sizes, although its control was absent.
The authenticated Gazebo request returned HTTP 409 and the library stayed
empty. The fixed run `runs/acceptance-compose-3e8034dedc70/` reported no
workspace findings. Its notebook described camera registration and
reference upload. The same HTTP 409 and empty-library check passed at both
viewport sizes. The run includes screenshots of each notebook.

The explicit synthetic parity run is in
`runs/acceptance-synthetic-demo-tQiMF12o/`. The actual CLI served the
built UI with a disposable store. Chromium loaded three objects with
five authored views each through the notebook. Their observations kept
`synthetic` and `scripted_demo_assertion` provenance. The report
persisted after reload, and the repeated request returned HTTP 409 with
the original object list intact. Drive remained disarmed.

```bash
bash tests/acceptance/compose/run.sh workspace-tools
```
