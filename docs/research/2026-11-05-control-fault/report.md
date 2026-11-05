# Native control fault and resource experiments

See the [incident and repair](../../review/2026-11-05-latched-gazebo-control-fault.md)
and [sanitized measured execution](execution.json). All experiments below are
CPU/shared-host simulation; physical-phone acceptance remains separate.

- Same-image, original default Mesa workers: 10-minute diagnostic subset passed,
  5.90 average CPUs, eight throttled periods; maximum control gap 30 ms.
- Same-image, two Mesa workers: 30-minute diagnostic subset passed, 3.06 average
  CPUs, zero sampled throttled periods; maximum control gap 30 ms.
- Full native app with original SAM worker ready: 1,778 observations over about
  30 minutes, no fault or unready observation. The 1 Hz sampled UI readout has
  median 5.9 FPS; sampled image-age bound median/P95 is 177/292 ms. These are UI
  readout samples, not total-frame throughput or phone touch latency.
- After the long idle, a separate Chromium Arm/Forward/release/Stop test passed,
  with about 6.0 cm native displacement and no page errors.
- After registration tests, deliberately pausing the isolated ROS bridge for
  350 ms caused a measured 330 ms step violation. A fresh camera remained visible,
  Arm stayed disabled, the real fault/80 ms limit appeared and independent Stop
  was acknowledged without clearing the fault.

The default-worker comparison also passed its shorter test. Later cumulative
throttling and this comparison do not prove the sole cause of the original
210 ms fault. The mitigation improves the measured resource budget; a real-time
guarantee and an unlimited reliable session are not established.

![Actual isolated injected backend failure, fresh camera and disabled Arm](native-fault-900.png)

![Replacement public Chromium preflight after acknowledged Stop](public-preflight-900.png)

The original failed phone session was replaced only after explicit authorization.
Raw credentials, authority epochs, source/frame paths and test scripts stay in
ignored `runs/2026-11-05-phone-unavailable/`. No agent movement/Stop/restart was
sent to the replacement after the phone invitation. Only owned disposable test
containers/servers are cleaned; the live phone host and old unrelated 18767
session are preserved. The 64 MiB archive failure remains, without evidence deletion.
