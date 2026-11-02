# Same-session proof of the app's Gazebo image source

Date: 2026-11-03 JST. Status: **PASS for the recorded image-source trace**.
This is a source-verification experiment, not a new latency, motion, AI or
physical-robot qualification.

## Why the earlier images look different

The original `original-vendor-gazebo.png` captures a pre-integration vendor launch:
empty world, external GUI camera, robot very small in the viewport. The original
`desktop.png` captures the later app profile: a robot-mounted camera looking at
an authored room with two colored boxes and walls. Those are different worlds,
viewpoints and sessions. Placing them in the report without a same-scene pair
made visual verification unnecessarily difficult; they are not a matching pair.

Hiwonder supplies the retained robot description/meshes/controllers. Project
`scene.py` constructs the **Gazebo SDF world and virtual sensor configuration**.
The room/boxes are authored fixtures. Gazebo renders those 3D objects; Python
does not draw their pixels with OpenCV for this profile. The older `make phone`
kinematic profile remains separate and does not acquire Gazebo merely because
this optional profile exists.

## Two viewpoints of the same paused world

Actual session: `runs/gazebo/20261103-021715-8041f382/`. An actual `gzclient`
connected to that app session's `gzserver`, not to a separately reconstructed
scene. Only the external GUI camera was repositioned using the installed
`gazebo.msgs.GUI` interface; robot/camera-link poses were not assigned.

| External Gazebo GUI: robot, boxes and walls | App HTTP camera image: robot's first-person view |
| --- | --- |
| ![Actual Gazebo GUI in the same app session](source-proof/gazebo-world.png) | ![Actual JPEG returned by the app, same paused world](source-proof/app-frame.jpg) |

The full [actual browser screenshot](source-proof/app-screen.png) is also retained.
Physics was deliberately paused to hold the source frame for exact comparison.
The GUI's paused time and increasing displayed-image age are expected; this is
not accumulated streaming lag. Controls remain unavailable on stale evidence.
The final sensor frame precedes the frozen physics clock by a normal sensor
sampling interval; the two viewpoints are not claimed to have identical pixels
or an identical rendering timestamp.

## Independent source-to-app comparison

1. An independent ROS subscriber records actual `sensor_msgs/Image` messages from
   `/puppypi/rgb/image_raw`, keyed by the original simulation stamp. It uses the
   same original CvBridge BGR conversion and container OpenCV JPEG quality 85 as
   the relay. No app image is used to construct this source record.
2. Read the app frame's source stamp and fetch its exact ID through
   `/api/frame.jpg?id=...`.
3. Independently decode the matching source JPEG on the host and encode quality
   80, matching the host runtime's second JPEG stage. Compare the full resulting
   byte stream with the actual app HTTP response.
4. Observe the existing browser `puppypi-camera-painted` event and verify that its
   frame ID is the same verified HTTP frame.

| Recorded check | Result |
| --- | --- |
| ROS source stamp | `271454000000` ns of simulation time |
| Original ROS encoding / optical frame | `rgb8` / `virtual_camera_optical` |
| Verified app frame | `f6269042-b39a-4960-97c1-b39a62e44fd6:2111` |
| Independent expected JPEG equals actual app HTTP JPEG | **True, byte-for-byte** |
| Both JPEG SHA256 hashes | `d5e237f07759083f7f996cf0f4cb807d4c55708357efaafec99f3a7e3e152524` |
| Browser-painted frame equals verified HTTP frame | **True** |

The [comparison and native-process record](source-proof/comparison.json) also
records the actual `gzserver` command and loaded library hashes. Its mapped
libraries include original `libgazebo_ros_camera.so`, Gazebo rendering/OGRE and
the project's thin timestamp wrapper. ROS introspection identifies `/gazebo` as
the image topic's publisher. Raw observer records, executed SDF/URDF, topic/node
information and auxiliary screenshot-tool installation log remain in ignored
run artifacts. The [first-stage source JPEG](source-proof/ros-frame-q85.jpg) is
retained separately; it is not falsely claimed to equal the twice-encoded app
JPEG before the actual codec stages are reproduced.

The first bounded observer ended before the pause, so the requested source stamp
was missing. That attempt is preserved as FAIL with no equality verdict under
`proof-attempt1/`. The repeat kept the observer alive through pause/copy and
produced the matching-stamp result above. No runtime code, renderer, model,
quality threshold or identity result was changed to obtain this proof.

## Cleanup and limits

The owned app/container, Gazebo GUI and temporary screenshot-tool installation
were removed after capture; no new image was built and the prepared runtime
image remains unchanged. Final owned-container inventory is empty. Existing
unrelated services and the earlier user-requested phone session were preserved.

This proves the recorded optional Gazebo profile's image path. It does not make
the separate OpenCV baseline a Gazebo renderer, qualify Internet teleoperation,
establish physical camera calibration or turn authored boxes into AI detections.
The previous public-tunnel freshness failure remains FAIL.
