# Navigation diagnostics

These are frozen experiment artifacts. The [manifest](manifest.json) gives the
original path and file hash for every entry. Some programs assume the original
working directory, devices, upstream checkout, external assets and private
inputs. They are for inspection, outside the operator runtime. A script alone
does not show whether the corresponding trial completed.

| Area | What to inspect |
| --- | --- |
| LightNav | [Initial results](lightnav/initial/result.json), [context audit](lightnav/context/result.json), [consumer semantics](lightnav/protocol/consumer-results.json), [scale check](lightnav/reverse/scale-check.json), [repetition protocol](lightnav/repeats/repeat_audit.py), [other-image protocol](lightnav/images/image_audit.py) |
| VLX-Go | [Queries](vlx-go/navigation/planned-cases.json), [responses](vlx-go/navigation/result.json), [decoder](vlx-go/decoder/result.json), [repeated runs](vlx-go/decoder/repeat-result.json), [CPU replay](vlx-go/cpu/cpu.json) |
| SigLIP experiments | [Query probe](siglip/queries/result.json), [precision comparison](siglip/decoder/summary.json), [absent targets](siglip/absence/summary.json) |
| Other approaches | [OmniVLA CPU result](omnivla/result.json), [MiniCPM](comparison/clean-minicpm.json), [VLX comparison](comparison/clean-vlx.json), [ReferTrack probe](comparison/refer_probe.py), [viSP](visual-servoing/visp-execution.json) |

See the original reports for [input and output interpretation](../../2026-12-07-vlx-go-io-audit/report.md),
[LightNav frame history](../../2026-12-08-lightnav05-video-context/report.md)
and [absence behavior](../../2026-11-12-follow-resolution/report.md).
Historical output is not an endorsement of a model, its accuracy, or use for
closed-loop physical motion.
