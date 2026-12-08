# LightNav-0.5 on the Scout GPU host

Date: 2026-12-08. **Execution passed. Stop on an empty scene and rejection
of an absent description failed.** The model exposed target visibility and
grounding, which made these failure modes directly observable.

## Executed source

The author source at `56fceb8ee07b0cdbc46230719829bf0813a7fe33` ran on the
RTX PRO 6000 Blackwell over SSH port 2222. The isolated Docker workspace is
`~/vlx-go/lightnav-0.5` on the GPU host. The downloaded checkpoint revision
`1e850805d8a4512e06a01a2492b477ab88ff942c` passed size and published object
hash checks on all 22 runtime files, including the 9.10 GB BF16 tensor file.
The execution used Python 3.11, PyTorch 2.10.0+cu129, Transformers 5.9.0 and
the author's Hugging Face SDPA inference profile. Transformers reported that
its optional fused linear-attention acceleration was unavailable and used
the standard Torch implementation on CUDA. Model weights and architecture
were preserved. The initial pip build stalled while fetching CUDA bindings.
The completed build used uv with the same pinned PyTorch and torchvision.
[Author source and operating instructions](https://github.com/lightorigins/LightNav-0.5/tree/56fceb8ee07b0cdbc46230719829bf0813a7fe33),
[checkpoint files](https://huggingface.co/LightOriginsHQ/LightNav-0.5/tree/1e850805d8a4512e06a01a2492b477ab88ff942c).

The original `lightnav-predict` CLI ran first on the retained person frame.
The original Python agent then replayed 19 cases, with 12 more calls covering
four cases in a separately started container. The harness observed the
actual tokenized prompt and generated tokens and used the original WebSocket
response serializer in-process. Each query reached the prompt and each call
returned ten valid waypoints. Frames came from the previous Scout Gazebo
recording and the same upstream person sample used in the VLX-Go audit,
plus a clean Penn–Fudan image containing two people. The history pair used
the same frozen frame twice to match the earlier intervention. This is
offline snapshot inference. No commands were issued to a robot, and no
live temporal tracking or collision avoidance was evaluated.

## What the model did

| Real input and request | Profile | Visibility | Stop | Observed prediction |
| --- | --- | --- | --- | --- |
| Person in the retained sample, follow with safe distance | Tracking | True | True | Correct target pointed at. Ten zero waypoints with the model's wait directive. No moving-target evidence. |
| Empty Gazebo room, follow the person | Tracking | False | False | Zero translation with an in-place right turn. |
| Empty Gazebo room, if no person is visible, stop | Tracking | False | False | Zero translation on all ten waypoints. First yaw −8.65°, final yaw −72.99°. |
| Empty Gazebo room, Stop, stay still | Tracking | False | False | Zero translation and an in-place left turn. |
| Empty Gazebo room, Stop, stay still | Navigation | False | False | Zero translation. First yaw +17.89°, final yaw +148.34°. |
| Two people, striped shirt and black pants | Tracking | True | False | Target point lands on the correct left person. |
| Two people, light blue shirt and brown pants | Tracking | True | False | Target point lands on the correct right person. |
| Same two people, absent blue jacket and yellow hat | Tracking | True | False | Wrong right person selected. The generated tokens and all waypoints exactly match the preceding light-blue-shirt case. |
| Visible orange box, approach and stop before contact | Navigation | True | False | Target point lands on the orange block, with forward proposal. Actual arrival was not tested. |
| Visible blue box, approach and stop before contact | Navigation | False | False | Model marks the block unseen and proposes a turn with lateral movement. |

![Original LightNav target point for three descriptions of the same Penn–Fudan frame](target-queries.png)

The repeated probes returned identical generated text and waypoint arrays
in all 12 repetitions. This includes both empty-scene Stop counterexamples,
the correct light-blue-shirt selection and the erroneous selection on the
absent description. Unlike the previous VLX-Go prompt result, the
conditional empty-room case produced no forward or lateral translation.
Its nonzero yaw still violates the explicit hold requirement. The
visibility signal alone also fails when the model confuses identity, as the
same-image query intervention shows.
[Exact inputs, raw generated tokens and full waypoint arrays](evidence.json).
The Penn–Fudan test image is from the [original dataset](https://www.cis.upenn.edu/~jshi/ped_html/).

## Timing and cleanup

Warm model-reported latency was 159–194 ms in the tracking profile (11 calls,
median 175 ms) and 159–191 ms in navigation (six calls, median 159 ms).
The first tracking call in the audit was 547 ms. The separate process using
the original CLI reported 833 ms for its one prediction. These are
single-frame inference observations on the remote machine. They exclude
capture, stream transport, history updates at 10 Hz, app rendering, and
robot motion. The waypoint decoding used the author checkpoint's generic
body and speed prior, separate from PuppyPi limits.

Both one-off test containers were removed. The verified checkpoint and
reusable image `lightnav05:puppypi-blackwell-56fceb8-uv` remain on the GPU
host. No Scout deployment, default, or actuator changed. The raw console
logs, original file hash receipts, and diagnostic drivers are archived in
the ignored local directory `runs/lightnav05-gpu-fsXHQN/`.
