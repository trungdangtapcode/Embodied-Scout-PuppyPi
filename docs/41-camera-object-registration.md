# Register objects directly from the camera

Date: 2026-11-04. User-authorized implementation of the
[camera registration proposal](40-camera-object-registration-proposal.md).
**The camera-to-Library workflow executes with original SAM on actual Gazebo RGB.**
This is operator-guided enrollment, not a trained identity classifier. Independent
segmentation quality, complete latency qualification and physical-phone acceptance
remain separate open gates. See the [execution report](research/2026-11-04-camera-registration/report.md).

## Start and use

Prepare the existing optional model environment once:

```bash
make enrollment-setup
make app-build
# Local Gazebo + app + supervised SAM worker:
make gazebo-register
# Or the same profile with an owned public HTTPS tunnel:
make phone-gazebo-register
```

The existing Gazebo source/image setup is required; see
[simulation integration](34-hiwonder-simulation-integration.md).
The original `make phone-gazebo` remains remote-only. It does not silently start
models. No new APK is required for this host-served console; the Android wrapper
is unchanged. Enter the new root HTTPS URL and pair using that session's token.

Registration sessions use the persistent `data/gazebo-registration/` store by
default, rather than a fresh store per run. `--data-dir /absolute/path/to/store`
or `TEACH_FIND_DATA_DIR` selects an existing store explicitly. The managed host
holds a nonblocking per-store lock; a second managed host using the same store
fails before starting its container/API. Do not point unmanaged concurrent hosts
at that store. Run-specific logs and pairing/tunnel details stay under `runs/`.

1. In **Observe**, choose **Register object**. Opening registration requests Stop
   and waits for a real zero-command acknowledgement. The workflow cannot arm or
   move the robot. A stopped camera/adapter produces an explicit error.
2. **Freeze frame** pins the exact displayed fresh JPEG. The server retains those
   bytes and produces a canonical RGB PNG; the editor and SAM use that same PNG.
   Once pinned, the image is historical evidence and may be reviewed without a
   new one-second annotation expiry. Expired live input is rejected, not replaced.
3. Drag **Box**, or add **Include / Exclude** points. Original SAM 2.1 tiny
   produces mask alternatives; no rectangle or image-matching baseline substitutes.
   **Undo** and **Reset selection** invalidate old prompt results explicitly.
   The subsequent [image viewport](49-registration-image-viewport.md) adds prepared
   pinch/Move/zoom/Fit interaction while retaining the same source-pixel prompts;
   consult its deployment state before expecting it on the active phone host.
4. Choose a mask, then **Use this mask**. Review its native-resolution enclosing
   crop and **Confirm this view**. The original RGB/background inside the crop is
   retained; the mask is stored separately. No new background-removal preprocessing.
5. **Add another view** for further captures. You may pause via **Back**, return
   to Drive, explicitly arm/reposition/Stop, and resume registration. Accepted
   references survive the pause. Every new view is selected and approved separately.
6. Name the object, confirm the views depict the same intended object, and
   **Save to library**. Names/grouping are operator assertions. A successful save
   commits the object, references, gallery revision and source/mask/prompt lineage.
7. Reopen the object in **Memory → Library**. **Add camera views** genuinely
   appends to the existing gallery using its expected revision. Old references
   are preserved. A conflicting edit or duplicate name leaves the draft intact.

**Replay** single-image captures also offer **Register object from capture**.
Historical timestamps/source mode remain historical. Registration owns a copy of
its source evidence; deleting the Replay capture does not orphan the reference.
**Upload references** remains an explicitly separate file-based registration path;
it is not a fallback when the required SAM model fails.

## Lifecycle and recovery

- One editable or paused draft globally, one authenticated owner; one model
  computation plus one replaceable full prompt. There is no live-frame FIFO.
- Eight approved views, 32 pinned images for retakes, 32 prompt points and 256
  prompt revisions per draft. Default idle expiry is 30 minutes; draft evidence
  budget is 64 MiB and registration blob budget is 256 MiB. Settings owns values.
- **Discard draft** cancels authority to publish; an in-flight native call may
  finish but cannot resurrect references. **Clear discarded drafts** explicitly
  removes that device's cancelled/expired drafts and unreferenced registration
  blobs. Saved reference lineage protects its source/masks/logits from cleanup.
  SQLite can retain freed filesystem pages for reuse; logical quota is separate.
- Host restart pauses editing; worker restart interrupts queued/running selections.
  Resume/re-prompt explicitly. Source images and approved views remain durable.
- A separate opaque HttpOnly device cookie preserves draft ownership across host
  restart/re-pairing on the same origin. Changing temporary tunnel origin or
  clearing browser cookies does not transfer that ownership. Saved Library
  objects remain shared to authorized sessions. No owner identity is invented.
- SAM source/checkpoint/device failures and deadlines are terminal worker errors,
  with no network download, device retry, rectangle or legacy-descriptor fallback.
  The worker exits nonzero on failure. After fixing the cause, restart explicitly.
- The supervisor terminates an over-deadline/stopped model child; no abandoned
  worker/model process should remain. The managed launcher stops its own worker,
  tunnel, API and exact owned Docker container on exit. It never globally prunes.
- Enrollment and interactive tracking use a shared per-store process lock and
  reject conflicting active selection. Registration never initializes Cutie.

For an existing host configured separately, point both processes to the same
store and profile; start the host with `PUPPYPI_ENROLLMENT_ENABLED=1`, then:

```bash
TEACH_FIND_DATA_DIR=/absolute/path/to/store make enrollment-worker
```

CPU is the default. `PUPPYPI_ENROLLMENT_DEVICE=cuda:0` explicitly selects CUDA for
both host and worker; unavailable CUDA/VRAM fails without a CPU retry. This turn's
execution used CPU only. Do not deploy the PyTorch worker on PuppyPi by inference
from these host results; Pi camera/relay, ROS/Gazebo and phone remain separate.

## Code and method trace

| Boundary | Actual implementation |
| --- | --- |
| App lifecycle / bounded HTTP | [useRegistration](../web/src/features/registration/useRegistration.ts), [registration API records](../web/src/features/registration/registrationApi.ts) |
| Landscape task / native dialog | [EnrollmentConsole](../web/src/features/registration/EnrollmentConsole.tsx), [frozen-source pointer/mask rendering](../web/src/features/registration/RegistrationSelection.tsx), [styles](../web/src/features/registration/enrollment.css) |
| HTTP acquisition / motion exclusion | [enrollment router](../teach_and_find/mobile/routes/registration.py), existing runtime Stop/ACK and camera adapter |
| Durable drafts / references / cleanup | [EnrollmentService](../teach_and_find/registration/service.py), new appended storage migration, [ObjectLibrary](../teach_and_find/library.py) |
| Original model adapter | [SamImageModel](../teach_and_find/perception/sam_image.py) → original `SAM2ImagePredictor.set_image/predict` |
| Model isolation / deadline | [worker](../teach_and_find/registration/worker.py), one supervised child process, explicit process lock |
| Provisioning / deployment | [setup](../scripts/provisioning/setup_enrollment.py), [managed Gazebo session](../scripts/gazebo_session.py), Make targets |

Source is pinned at SAM revision `2b90b9f5ceec907a1c18123530e92e794ad901a4`;
checkpoint SHA-256 is
`7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69`.
Actual imported predictor file/hash is recorded, not merely the configured clone.
Preserve the existing float32/tiny profile: original preprocessing, zero threshold,
three mask candidates, explicit disabled dynamic/CUDA hole/sprinkle postprocessing.
The shared tracking SAM preview calls this same adapter without caching, preserving
its former re-encoding behavior. No temporal Cutie quality improvement is claimed.

Each reference preserves source JPEG, canonical PNG/pixel hash/decoder, frame and
camera provenance, capture time and unknown clock uncertainty where appropriate,
full prompt/revision, chosen mask, raw scores, logits, crop, upstream provenance
and approving actor/time. Model inference consumes pixels/prompts, never Gazebo
object labels or poses. Unknown viewing angles stay null.

The default Library still computes its disclosed handcrafted spatial descriptor
for compatibility. The learned vision worker reads reference images and computes
its genuine features independently. This descriptor is not SAM/DINO inference,
not an identity verifier and not a fallback. Adding/replacing references changes
the gallery revision; historical search certificates cannot qualify a newly
registered gallery even if some pixel hashes coincide. No sighting/room location
is automatically asserted by registration.
