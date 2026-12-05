# Open Drive after sustained Observe

Host the normal three-robot Fleet with Gazebo cameras and the original
Hiwonder ARM SDK. Pair one Chromium operator. Select Alpha and leave the
Observe camera open for 60 seconds, with no Arm, movement or injected faults.
Every two seconds compare the painted source ID with the camera session and
read the actual simulator and SDK readiness from Scout. Keep the first fault,
its timestamp, RPC stage and the contemporaneous painted camera evidence.

Open Drive in the same page. Confirm that a fresh image and ready SDK permit
explicit Arm. If a fault is latched, verify Arm stays disabled and **Copy error**
copies the observed reason and stage. Preserve this as a failed idle-readiness
run even if later recovery is possible. If ready, hold Forward until signed
Gazebo displacement and the original SDK motion-command counter advance.
Release and use **STOP**, then compare the new acknowledgement and SDK stop
counter. Retain the first state response after STOP and wait for the camera
metadata to carry the newer SDK counter. HTTP acceptance, the host zero
acknowledgement and observed SDK metadata can arrive at different times.
Verify that no peer robot was sent motion or lost its camera session.

Compare the default deployment with the existing optional 20 ms CPU quota
period at the same quota, motion settings and RPC deadline. Run the comparisons
in separate deployments. The charter does not qualify the separate Stop-distance
gate or physical behavior. The CPU readings come from the two live Alpha
container cgroups before and after the window on the Linux Docker host.

```bash
PUPPYPI_SDK_RPC_TRACE=1 python3 tests/acceptance/fleet/matrix.py drive-after-monitoring
PUPPYPI_SDK_RPC_TRACE=1 SCOUT_FLEET_ALPHA_CPU_PERIOD_US=20000 \
  python3 tests/acceptance/fleet/matrix.py drive-after-monitoring sdk-timeout-recovery
```

## Default-period repeat after the Drive deadline change

The Chromium and original Gazebo/SDK run
`runs/acceptance-fleet-a99d8e67c9f6/` passed on December 5. All 31 samples
across the one-minute Observe window showed fresh and ready camera/SDK
state, with no recorded RPC timeout. The painted camera advanced from
sequence 312 to 660 in the same session. The ordinary Gazebo cgroup had an
eight-CPU cap and 100 ms enforcement period. Its throttle count stayed at
zero during the sampled window. The SDK cgroup added 25 throttled periods.

Drive then allowed explicit Arm. Gazebo measured 2.72 cm of signed Forward
travel and the original SDK count reached four motion commands at that
observation. Release and Stop produced a new zero acknowledgement. Scout
observed a newer SDK stop count 78.37 ms after the test issued Stop. This
interval measures observation of the receipt. The separate distance gate
still applies. The catalog verified the deployment and teardown evidence
in `runs/acceptance-matrix-7rfu3iu2/`.

The combined-layout replay after the integer ROS timestamp change,
`runs/acceptance-fleet-b9b9508f0310/`, also passed. It completed 31 samples
over 60 seconds with no SDK timeout. Both Alpha cgroups recorded zero
additional throttled periods during that window. After explicit Arm,
Gazebo measured 2.39 cm of Forward travel and the operator's Stop was
followed by a newer SDK stop count. The browser received the Stop HTTP
reply after 45.05 ms. The matrix verified teardown for this case and the
separate SDK timeout recovery replay in `runs/acceptance-matrix-l4gsi1b0/`.
