# Onboard PuppyPi source, SDK and configuration backup

Date: 2026-11-12. Status: **SELECTED BACKUPS DOWNLOADED AND HASH-VERIFIED**.

The user requested local copies of the controller, IMU code, policies/models
and material that may exist only on the Raspberry Pi. This is preservation of
the actual device's files, not a source checkout reconstructed from a paper.

Local destination: `.upstream/puppypi-device-20261112/` (ignored by Git).
Execution inventories, errors and motion records: `runs/2026-11-12-pi-deploy/`.
No backup material is committed or published. Treat it as private robot material;
this is not a credential audit or a license to redistribute proprietary binaries.

## Verified local artifacts

| Collection | Regular-file records | Source bytes | Gzip archive bytes | Archive SHA-256 |
|---|---:|---:|---:|---|
| Noetic workspace/SDK | 7,331 | 713,166,010 | 135,544,460 | `93a3f1c1a50f55000b771d739c4f884f6f3ce9ad930b565e2086833fd3a0dfa3` |
| ROS 2 workspace | 5,566 | 652,873,392 | 294,630,141 | `57a1310eacafa34a349ab3a7cf9e42271f713ea08c7464f5e48552cea4f65bdd` |
| Pi-host material | 8,495 | 684,728,832 | 183,075,336 | `57a8d820acb8e9e4612ef9c1ed50b83e2f9071fa509982a3e22de4613ec43ac2` |
| Additional critical source copy | 941 | 55,490,719 | 18,341,400 | `6354e1c84dd9d94fb5b4f7554f590763c8ed050024e7469ca3e4ee7ef1b984c8` |

The three main collections contain 21,392 regular-file path records and
2,050,768,234 source bytes. Their archives total 613,249,937 bytes. These are
collection totals, not a claim that duplicated contents are unique. The critical
copy overlaps the main collections and is retained separately for quick access.
All recorded main-collection read-error lists are empty. Verification covers
captured manifest records; full-device completeness and restoration are untested.

The backup root contains `backup-receipts.json`, `critical-receipt.json`,
the four archives, regular-file copies and manifests. Additional private records
include `noetic-ros-parameters.yaml`, `actual-imu-sample.yaml` and
`private-container-inspection.json`. The backup directory is private to its
owner. Container metadata may contain sensitive configuration; a historical
embedded source-label phrase about credentials is not a credential audit.

## Selected backup scope

| Collection | Actual selected material |
|---|---|
| `noetic` | Existing `puppypi` container: full `/home/ubuntu/puppypi`, `/home/ubuntu/software`, and camera-info directory if present. |
| `ros2` | Existing `test` container: full `/home/ubuntu/ros2_ws`, software and camera-info directories if present. This container was not selected for physical control. |
| `pi-host` | PuppyPi software/custom test directories, host-side Docker source/tmp mounts, Hiwonder toolbox, third-party material, udev rules, audio and boot configuration where present. |

Build outputs and installed workspace files are included because required ARM
SDK components may be binary-only. Python caches, generic caches, Node modules
and Gradle caches are excluded. This is an application/vendor backup, not a
bootable SD-card image or a backup of the complete OS/container image store.
No files on the Pi are deleted or replaced by the backup operation.

Each collection retains a gzip tar archive, embedded manifest, standalone
manifest and local regular-file copies. File SHA-256 values are computed from
the bytes streamed into the archive and checked on the development host.
Symlink records belong to the archive; absolute robot symlinks are not created
in the host's extracted source tree. Live filesystem copies do not establish
a globally atomic disk snapshot or a tested restoration.

## What the source inventory establishes

- Actual running Noetic controller: `puppy_control/scripts/puppy.py`, generated
  ROS message/service definitions and bringup/configuration.
- Native gait/servo implementation: installed `HiwonderPuppy.so` with Python
  wrappers, servo controller, controller-board SDK and action-group data.
  A `.so` is a compiled library, not recovered Python/C++ implementation source.
- IMU-related source includes controller-board message parsing/publication,
  the IMU helper embedded in `puppy.py`, and third-party IMU/SLAM utilities.
  File presence does not establish active balance feedback. The inspected
  Noetic initialization sets `self.puppy.imu = None`.
- Found model files include NanoTrack ONNX models, face-detection Caffe weights,
  example TensorRT engines and Silero VAD ONNX files. These are vision/speech
  assets, not evidence of a learned locomotion policy.
- No `.pt`/`.pth`/`.ckpt` RL locomotion checkpoint was found in the source roots
  inspected so far. Do not turn that scoped search into a claim about every
  possible file on the SD card.

An initial source-only archive attempt failed because Python 3.8's streaming
tar API rejected `compresslevel`. Its error/partial archive are preserved.
The subsequent full-backup stream uses the compatible API and completed with
the verification receipts above. The [model inventory](67-onboard-model-inventory.md)
deduplicates ten discovered model files by content hash. None was executed.

The user reported stepping legs without clear translation after direct vendor
commands. Backup success cannot close that [physical-control failure](65-physical-pi-control.md)
or justify replacing the proprietary gait with an invented implementation.
