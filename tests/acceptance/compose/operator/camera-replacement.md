# Camera replacement after a damaged JPEG

Host the ordinary single-robot Compose console with original Gazebo RGB
and the Hiwonder SDK. Pair in Chromium, open Drive and wait for a decoded
camera image. Use Arm without commanding movement. Observe a painted
frame identity and the decoded pixels in the camera viewport.

Delay the next frame responses until the current viewport is stable. Fetch
a newer JPEG from the actual Scout endpoint and damage only the delivered
body in the test browser. Keep its real frame ID and capture timing in
the run evidence, and hold the remaining camera deliveries. Verify a
new acknowledgement of zero and that the controls are locked. The last
complete viewport image and its provenance must survive the damaged
replacement. It must remain visible as it ages past the host threshold.
No paint event may identify the damaged frame as displayed.

Release the real deliveries and verify that a new image from the same
Gazebo source paints and clears the decode alert. The app must allow
explicit Arm again and keep the robot disarmed until the operator
requests it. Retain screenshots, browser pixel hashes, frame IDs and host
stop state. This charter measures browser presentation and motion admission
in simulation.

```bash
bash tests/acceptance/compose/run.sh camera-replacement
```
