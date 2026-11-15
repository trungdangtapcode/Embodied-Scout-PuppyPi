# Models actually found on the PuppyPi

Date: 2026-11-12. Scope: the downloaded Noetic, ROS 2 and Pi-host application
backups described in [the backup record](66-onboard-backup.md).

The inventory contains **10 distinct model/candidate files, grouped by SHA-256**,
representing seven functional groups and 42,162,418 bytes in total. Repeated
copies across workspaces and the critical-source backup are counted once.
Presence, successful backup and model execution are separate evidence states.
No model below was loaded or inferred during this hardware/backup task. The
development host's GPU remains unused.

## Downloaded model files

Roles below are identified from filenames and their containing examples, except
NanoTrack's generic tracking interface, which is supported by the upstream
documentation. Engine architectures, export settings, checkpoint lineage and
runtime compatibility have not been independently qualified.

| Group | Actual files | Bytes | SHA-256 prefix | Location / role evidence |
|---|---|---:|---|---|
| NanoTrack backbone | `nanotrack_backbone_sim.onnx` | 1,056,849 | `530bdd0cd00f` | Noetic `large_models/scripts/resources/models/`; appearance feature model for the packaged tracker. |
| NanoTrack head | `nanotrack_head_sim.onnx` | 726,198 | `0d8c0637be84` | Same directory; localization head paired with the backbone. Exact upstream version unverified. |
| Face detector | `res10_300x300_ssd_iter_140000_fp16.caffemodel` | 5,351,047 | `510ffd2471bd` | Noetic `face_detect/scripts/models/`; filename indicates the Res10/SSD face model. |
| QR detection | `detect.caffemodel` | 965,430 | `cc49b8c9baba` | ROS 2 `hiwonder_example/.../qrcode/opencv_3rdparty/`; packaged QR example asset. |
| QR super-resolution | `sr.caffemodel` | 23,929 | `e5d36889d8e6` | Same example; paired super-resolution asset. |
| YOLOv5n example | `yolov5n.engine` | 7,320,225 | `1f0e3917c8a5` | ROS 2 `hiwonder_example/.../yolov5_detect/`; serialized engine, not a portable ONNX checkpoint. |
| Garbage example | `garbage_classification_320s_6_2.engine` | 15,997,223 | `e89bef087588` | Same YOLO example folder; intended task inferred from filename. |
| Traffic-sign example | `traffic_signs_640s_7_0.engine` | 7,113,598 | `b58dcc8d3e99` | Same example folder; intended task inferred from filename. |
| Silero VAD | `silero_vad.onnx` | 2,327,524 | `2623a2953f6f` | ROS 2 speech/Silero source tree and Pi-host test copy; voice activity detection. |
| Silero VAD half variant | `silero_vad_half.onnx` | 1,280,395 | `1e0b195ad480` | Same speech tree; named variant retained separately by content hash. |

Complete paths, duplicate locations and full hashes are in the private
`runs/2026-11-12-pi-deploy/onboard-model-inventory.json`. The original files are
under ignored `.upstream/puppypi-device-20261112/`; they are not committed or
redistributed. Per-checkpoint licensing and training provenance are unverified.

## What NanoTrack does

NanoTrack is a lightweight learned single-object visual tracker. A typical
interface initializes it with an RGB image and a selected bounding box, then
updates the box on later images and exposes a tracking score. OpenCV documents
the separate backbone and localization head.

It does not by itself provide object names, a world model, robot-local
waypoints, a gait or motor commands. Tracking a box and physically following
that instance require separate, evaluated integration. Finding these files does
not qualify target-loss recovery or exact-instance recognition.

Primary references: [original NanoTrack repository](https://github.com/HonglinChu/NanoTrack)
and [OpenCV TrackerNano interface](https://docs.opencv.org/4.13.0/d8/d69/classcv_1_1TrackerNano.html).
The packaged weights have not been hash-matched to a named upstream release;
do not assign them a v2/v3 version from their filenames alone. No inference
FPS, accuracy or existing-app reuse is claimed by this inventory.

## Controller, IMU and motion-policy distinctions

| Material | Actual representation | What it establishes |
|---|---|---|
| `HiwonderPuppy.so` | Installed ARM compiled library, 2,783,488 bytes | A real proprietary/native gait SDK exists and was copied. Its binary is not recovered C++/Python source or evidence of RL. |
| `puppy_control/scripts/puppy.py` | Actual Hiwonder ROS 1 source, message/service interfaces | The running vendor controller calls the installed SDK. Direct commands used this path. |
| Servo/controller-board SDK | Python wrappers, hardware messages and calibration | Actual actuator/sensor transport code and device configuration; not a learned policy. |
| IMU code | Controller-board IMU messages, helper/filter code and third-party utilities | IMU-related implementations exist. The inspected PuppyPi initializer sets `self.puppy.imu = None`; active balance is not established by file presence. |
| Action groups | Packaged motion/action data such as `.d6a` | Recorded/programmed actions, not demonstrated neural locomotion checkpoints. |

No `.pt`, `.pth`, `.ckpt` or `.safetensors` locomotion checkpoint was found in
the inspected application backups. This is a scoped result, not an exhaustive
claim about the complete SD card or proof that no extension embeds parameters.
The vision/speech files above must not be described as a locomotion policy.

## Runtime limits

The `test` ROS 2 container and its packaged model assets were not selected for
physical control. A serialized engine being present on that filesystem does
not prove it executes on this Pi or has compatible hardware/runtime versions.

The requested current operator flow is **manual control without AI**. None of
these models is needed to send a bounded command to the official driver. The
earlier direct-driver experiments produced leg motion but no clear body
translation according to the user; that hardware outcome remains FAIL and is
tracked separately in [the physical-control record](65-physical-pi-control.md).
