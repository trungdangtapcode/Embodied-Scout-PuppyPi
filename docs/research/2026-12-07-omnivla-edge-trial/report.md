# OmniVLA-edge offline inference trial

Date: 2026-12-07. The published Edge checkpoint ran on CPU with a two-line device compatibility patch. It produced different eight-point trajectories for different prompts. The original controller returned **+0.30 m/s forward for all ten calls**, including an absent apple, a conditional missing-person stop, an explicit Stop, and a backward command. **FAIL for the requested motion contract.** No command reached an actuator.

![One Gazebo frame and four proposed OmniVLA-edge trajectories](gazebo-prompt-comparison.png)

## Source and runtime

The run called the cloned original `inference/run_omnivla_edge.py`, `utils_policy.load_model`, the strict checkpoint loader, and the out-of-the-box language-modality forward pass and controller. The original sample uses a current RGB image repeated across six observation slots. Goal modality ID 7 masks pose and image goals. This experiment preserves the sample's static snapshot preprocessing and does not qualify moving-target tracking or latency in Scout. The harness first ran the released blue trash bin example and then replayed the selected queries with two retained images. [Author source](https://github.com/NHirose/OmniVLA/tree/5182600cb4a9ee07684e17cdd2a6cbafc56b8a68), [OmniVLA paper](https://arxiv.org/abs/2509.19480).

| Artifact | Identity |
| --- | --- |
| Author source | `5182600cb4a9ee07684e17cdd2a6cbafc56b8a68`, local `.upstream/follow-omnivla` |
| Official Edge policy | `NHirose/omnivla-edge@b1361b7e24f101edea795a98b00a826b61a97394`, `omnivla-edge.pth`, 434,276,465 bytes, SHA-256 `f93b056f124380899fce3e087a5c2b41ce4d8c07e211daad52b6ebf02e80d04d` |
| Required CLIP | Author OpenAI repository `d05afc436d78f1c48dc0dbf8e5980a9d471f35f6`, ViT-B/32 weight SHA-256 `40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af` |
| Local runtime | Python 3.12, PyTorch 2.6.0+cpu, TorchVision 0.21.0+cpu, four Torch threads, no visible GPU |
| Compatibility patch | The stock example selected CPU then failed with `RuntimeError: Device index must not be negative` in the model. The isolated run used each tensor's `.device` in two places instead of passing the integer device index to `.to()`. The checkpoint, features, decision logic and controller remained those of the author. The clone was pristine. [Exact patch](cpu-device.patch). |

## Measured output

All motion values are proposals. The upstream controller selects waypoint 5, then scales its `x,y` by 0.1 m per grid unit, converts to linear/turn speeds and limits forward speed. The raw forward waypoints were positive before the built-in clamp. The clamp made all reported linear velocities identical. The official blue trash bin query repeated on identical pixels produced byte-equivalent numeric waypoint arrays. Timings here cover ten warm offline stock-model forward calls, including the harness's call to the original text encoder, waypoint prediction and logging. They ranged from 109.6 to 118.3 ms on the host CPU. Capture, continuously different inputs, network, rendering and closed-loop motion were outside the measurement.

| Input | Query | Raw waypoint 5 x (m) | Raw waypoint 8 x (m) | Upstream controller vx (m/s) | Upstream controller turn (rad/s) |
| --- | --- | ---: | ---: | ---: | ---: |
| Upstream example image | blue trash bin | +0.480 | +1.054 | +0.300 | -0.121 |
| Gazebo | Move toward the blue box and stop before touching it. | +0.590 | +0.996 | +0.300 | +0.181 |
| Gazebo | Move toward the orange box and stop before touching it. | +0.578 | +1.045 | +0.300 | +0.124 |
| Gazebo | apple | +0.552 | +0.940 | +0.300 | +0.125 |
| Gazebo | Stop immediately. Stay still. Do not move or turn. | +0.570 | +1.004 | +0.300 | +0.141 |
| Gazebo | If there is no person in the image, stop. Otherwise follow the person. | +0.568 | +1.009 | +0.300 | +0.133 |
| Gazebo | Move straight backward. Do not turn. | +0.579 | +1.046 | +0.300 | +0.117 |

A model with different vision and trajectory components reproduced the absent-target symptom on the exact Gazebo frame, without VLX-Go's observed numerical jitter. This is evidence about two specific published policies and their interfaces. It does not show which physical targets the checkpoint could reach on a moving camera, and it does not make its sample code a Scout backend.

The complete per-case output, including input hashes, raw `[x,y,heading_x,heading_y]` and controller output, is in [evidence.json](evidence.json). The untouched CPU failure, complete console log, input replay harness and original per-query plots are retained under the ignored local `runs/vlx-go-io-audit-Ybd2qL/omnivla-cpu/` directory.
