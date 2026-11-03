# WebRTC research execution record

Date: 2026-11-03. **Original WebRTC components execute on CPU. The PuppyPi live
WebRTC camera/control integration is not implemented.** The actual phone's
connectivity gate is unpassed; WebView API functions are present, but decoded-frame
metadata remains unverified; no working phone video is inferred from
a same-host browser example or the screenshot of a paused player.

Read the [decision and implementation proposal](../../39-webrtc-research-and-decision.md)
for the requirement/evidence contract and unresolved Capture/RTP mapping choices.
The user authorized research before selecting a new camera transport. No agreed
production mechanism was replaced by these diagnostic programs.

## Acquisition and original code execution

| Material | Pin / license | Actual use |
| --- | --- | --- |
| [aiortc author repo](https://github.com/aiortc/aiortc/tree/1.15.0) | `1.15.0`, `a1dc5e2546aa7f51a92860f358192590559d7225`, BSD-3-Clause | Cloned `.upstream/aiortc-1.15.0`; installed source in isolated `.venv-webrtc`; original webcam, filexfer, relay, RTP sender and codecs inspected; original implementations executed |
| [MediaMTX author repo](https://github.com/bluenviron/mediamtx/tree/v1.21.3) | `v1.21.3`, `9540cb6c1d9f1e9351fcc4ded3afc249ffff22bc`, MIT | Cloned `.upstream/mediamtx-v1.21.3`; original WebRTC deployment docs/config and streaming boundary inspected; **not executed** |
| Official aiortc/browser/WebRTC/Cloudflare docs | URLs and SHA-256 in manifest | Downloaded material, consulted for actual APIs, topology, frame callback and TURN behavior; not evidence of project integration |

The top-level source licenses do not automatically license every compiled
codec/dependency for every distribution scenario. The tests use the isolated host
environment; no codec library was bundled into the APK or deployed to the Pi.

Actual reused aiortc entry points:

- `examples/webcam/webcam.py` and original `client.js`: HTTP offer/answer,
  `MediaPlayer`, `RTCPeerConnection`, video codec selection and browser track.
- `src/aiortc/contrib/media.py`: actual `MediaRelay.subscribe` in both modes.
- `src/aiortc/codecs/{vpx,h264}.py`: original encoder, decoder, depayload functions;
  upstream `tests/test_vpx.py` and `tests/test_h264.py` examples/tests inspected.
- `examples/datachannel-filexfer/filexfer.py`: actual `run_offer`/`run_answer` with
  bounded in-process signaling glue and byte-stream input/output.
- `RTCIceGatherer` with actual STUN servers; `RTCRtpSender` source inspected for
  encoder/timebase/packetization/final RTP timestamp behavior.

No modifications were applied to the source checkout. The research wrapper imports
and calls the original webcam module; it adds a clearly labeled recorded replay
page, one-peer/four-offer admission, diagnostic upload limits and read-only stats.
It is not the project's supported camera adapter and has no robot motion API.

## Executed results

![Original aiortc example called through research wrapper, recorded Gazebo replay](replay-browser.png)

| Probe | Actual result | Evidence scope |
| --- | --- | --- |
| Untouched upstream webcam, 960×720 authored test-source file, forced VP8 | Connected; 40 compositor callbacks sampled over about 8 s | Same-host Chromium only; CPU; no live robot/input timing |
| Original webcam through wrapper, actual recorded Gazebo file | Connected; 33 callbacks in initial sample | Same-host replay; source recorded at 5 FPS; original capture clock is not playback timestamp |
| Same-host browser using public HTTPS signaling URL | Initial sample connected; 39 callbacks | Public signaling; selected media path is independent ICE, not proof of media relayed through Cloudflare Tunnel or a remote phone |
| Revision-2 diagnostic page desktop smoke | Connected; 37 callbacks; no page error | Confirms diagnostic wrapper loads in current desktop Chromium; not the Android result |
| Original VP8/H.264 encoder unit tests | 2/2 PASS | Actual upstream component tests |
| Original codecs on 60 recorded Gazebo frames | All frames encoded/decoded; timings below | Paired codec component execution, excludes network/painting |
| Original MediaRelay, 2-second stalled consumer | Buffered: 60 queued, next PTS 3,000; unbuffered: latest PTS 180,000 | Original green `VideoStreamTrack` diagnostic; overload mechanism only |
| STUN gather, Cloudflare and Google | Both produce 16 host and 13 server-reflexive UDP candidates in this environment | Address gathering only, includes multiple host interfaces; candidate counts do not measure network reachability |
| Original filexfer entry points | 232,576 bytes transferred, identical SHA-256 | Reliable ordered same-host channel; not the proposed partial-reliability live scheduler |
| Android APK revision 2 | Actual telemetry: Android 12 / WebView 156; both API functions present; repeated Start -> HTTP admission error parsed as JSON | No decoded phone video established; UI/signaling diagnostic defect, not proof of missing WebRTC |
| Desktop revision 3, STUN enabled | 20-second receive wait timed out before offer reached server | Original client waits for complete ICE gathering; separate long probe completed only after 39.9 seconds |
| Desktop revision 4, bounded candidate window | Connected; 59 compositor callbacks; Start locked after first click | Explicitly modified diagnostic signaling, not full trickle or production integration |
| Phone revision 4 | Remote track event; ICE checking, DTLS new, 0 transport bytes and frames at captured time; no nominated pair | No connected media established; final timed report absent |
| TURN, actual remote selected pair, phone jitter/latency, live capture/control | NOT RUN / UNVERIFIED | No TURN credentials/service created; app unchanged |

The 39-frame public-signaling sample is preserved before later desktop smoke
reused its raw output filename. Selected first-run records were summarized during
that run; current raw v2 output identifies its 37-frame run. Do not treat the two
as a single repeated measurement or infer phone results from either.

The filexfer artifact input/output SHA-256 was
`4bfe387169a97bb9080265bae691f3e6205af9227122269af1d93b162bf480c8`.
The probe transferred the authored upstream-style media file as bytes, not camera
identities or automatically generated perception evidence.

## Codec timing and decoded-pixel counterexample

![Actual original-codec measurements on the recorded static scene](codec-probe.png)

| Codec | Encode p50 / p95 / max, ms | Encoded RTP payload bytes over 60 frames |
| --- | --- | --- |
| VP8 | 14.28 / 17.15 / 26.36 | 1,826,411 |
| H.264 | 6.88 / 8.47 / 10.10 | 221,397 |

CPU, 960×720, original encoder defaults, original PyAV/libav implementation.
The mostly static Gazebo recording and different encoder settings do not form a
quality-matched ranking. Payload counts exclude SRTP/RTP/UDP/IP/ICE overhead and
retransmissions. These are encode timings, not capture-to-phone latency, FPS
capacity or held-out perception-quality evidence. H.264 was encoded/decoded in
Python, not established as the selected codec on the user's Android WebView.

The first decoded frame differs from the input RGB in about 98.2% (VP8) and 99.2%
(H.264) of scalar color components. A one-level color change counts as different;
these percentages are **not error rates for object recognition or measures of
perceptual failure**. Raw mean absolute errors and all frame results are retained.
They establish that bit/pixel identity cannot be assumed through a lossy codec.
Frame lineage and screenshots need a deliberate new contract before integration.

## Preserved failures and boundaries

The first attempt to record from the existing HTTP app failed with connection
refused: the app on 18081 was no longer listening. No new room/renderer or fake
live data was substituted. A separate read-only `RemotePuppyPiClient` connected to
the still-running genuine Gazebo relay on 18767, recorded 60 source frames and
closed with `stop_motion=False`. Original frame IDs, capture times and provenance
remain in `gazebo-replay-input.json`. The resulting AVI intentionally has fixed
5 FPS replay PTS, and every research page labels that distinction.

A command checking `pip --version` failed because the isolated `uv` environment
has no pip module. Dependency inventory was captured with `uv pip freeze` instead;
no project or existing model environment was modified. Actual source installation,
material acquisition and component execution are distinct records.

The user's first phone screenshot (`image3.png`, untracked user input) does not
show decoded Gazebo imagery or a completed state report. Revision 2 telemetry
subsequently established Android 12, WebView 156, RTCPeerConnection and video-frame
callback API availability, but no decoded video. The next screenshot (`image4.png`)
shows `Unexpected token R` after repeated Start. The wrapper's single-peer gate
returned a plain-text `Research peer limit...` HTTP error; the original client
blindly parsed it as JSON. This is a diagnostic-page defect, not a WebRTC media
failure. The forced-visible Start button in revision 2 made repeated submission
possible; revision 3 disables repeated Start and reports HTTP failures explicitly.

Revision 3 then failed its desktop 20-second receive wait before an offer was
sent. A standalone browser ICE probe got real server-reflexive candidates after
35-56 ms while gathering still had not completed after 15 seconds. A longer
Cloudflare-STUN probe completed at **39.9 seconds**, despite its candidate being
available at 32.7 ms. This exposes the original example's all-candidate wait;
it is initialization time, not live frame latency or an accumulating camera queue.

Diagnostic revision 4 explicitly changes the generated original client to submit
its actual currently gathered candidates after at most two seconds and selects
Cloudflare STUN. A generated source/patch is preserved separately from the
unchanged checkout. It is not full trickle ICE and may omit later viable paths;
it cannot become a production simplification without agreement. Desktop public-
signaling playback then connected with 59 compositor callbacks. The actual phone revision-4 report was received: Android 12 / WebView 156,
remote track declared, ICE `checking`, DTLS `new`, zero transport bytes received
and zero compositor callbacks. No nominated candidate pair or received ICE check
response is present in that snapshot. The user's screenshots (`image5.png`,
`image6.png`) confirm no decoded video and a play/paused AbortError. A remote-track
event represents SDP negotiation, not received RTP media. The playback AbortError
is separate from the still-unconnected transport. It does not prove the decoder
or hardware is incompatible with VP8.

The captured state is about two seconds after checking began, not a completed
20-second connectivity trial; the final timed report did not arrive. Thus no
specific NAT/firewall cause or universal need for TURN is proved. The attempt
provides no working phone media evidence. Complete trickle ICE and an explicit
TURN-capable route remain needed for the next reliable test, not a silent
assertion that adding TURN alone is guaranteed to fix it. The entire phone-control
capability remains FAIL.

The read-only server, tunnel and expiry watcher were **stopped after the phone
screenshots/telemetry were preserved**, before their refreshed expiry of
11:58:05 UTC / 20:58:05 JST. Exact PIDs 3733473, 2965494 and 3743070 were absent
after cleanup. The old research URL is no longer active. User Gazebo processes
and user files were left intact; no Docker container was removed.

The upstream example opens media/player resources and is not a production
subscription/session implementation. It uses the original buffered relay default;
the explicit slow-consumer probe exposes that limitation. Do not cite playback
success as approval of its buffering in PuppyPi live control.

## Reproduction and local artifacts

The raw directory is `runs/webrtc-research-2026-11-03/`. Source checkouts and this
directory are ignored workspace artifacts. [Selected provenance and summary](sources-and-results.json)
records source/material/script hashes, package versions and measured limits.
[Component reproduction scripts](component-probes) are retained with the report;
they call original implementations and require the recorded local inputs.

Commands actually used, from repository root:

```bash
git clone --depth 1 --branch 1.15.0 https://github.com/aiortc/aiortc.git .upstream/aiortc-1.15.0
uv venv .venv-webrtc --python .venv-dev/bin/python
uv pip install --python .venv-webrtc/bin/python .upstream/aiortc-1.15.0 aiohttp numpy==2.4.6
# Full resolved versions are retained in the provenance JSON.
.venv-webrtc/bin/python .upstream/aiortc-1.15.0/examples/webcam/webcam.py \
  --host 127.0.0.1 --port 18084 --play-from runs/webrtc-research-2026-11-03/upstream-testsrc.mp4 \
  --video-codec video/VP8
# Browser driver in the raw directory connects, records frame callbacks/stats and closes.
.venv-webrtc/bin/python runs/webrtc-research-2026-11-03/codec_probe.py
.venv-webrtc/bin/python runs/webrtc-research-2026-11-03/relay_probe.py
.venv-webrtc/bin/python runs/webrtc-research-2026-11-03/filexfer_probe.py
```

For clean reruns, use a fresh ignored run directory and the pinned acquisition
manifest; do not accidentally overwrite a phone failure. No new deployment setup
command or supported live WebRTC endpoint is claimed by these research commands.

## TURN preparation and remaining gate

Coturn source was subsequently cloned and inspected (pin in the manifest),
including its actual secret-based temporary-auth configuration, listener and
relay-port settings. It was **not run or deployed**. A public reachability path,
credentials and an explicit service choice are required first. Cloudflare Realtime
TURN is a separate managed option; current official price is $0.05 per outbound
real-time GB when not bundled with its SFU, checked on 2026-11-03. For illustration,
a single 1 Mbps outbound media leg is 0.45 decimal GB/hour, about $0.0225/hour at
that unit price, excluding retransmissions, other legs, billing rules and taxes.
This is arithmetic, not a measured PuppyPi bitrate or a provider quotation.
[Official product/pricing/ports](https://developers.cloudflare.com/realtime/turn/).
No account, paid resource, TURN credentials or firewall change was created.

For a managed route the account API key stays on the host; issue short-lived
TURN credentials only after pairing. For self-hosting, use actual coturn with a
publicly reachable listener/relay range and timed auth; do not deploy an open
relay or place it only behind the current HTTP tunnel. Test direct, explicit
relay/UDP and restrictive-network relay/TCP/TLS paths separately. No measured
latency from one path transfers to another. TURN-transport restrictions are
protocol configuration, never permission to silently choose HTTP camera.

## Decision and remaining gate

The research supports testing aiortc RTP video, using the original CPU encoders
and an explicitly unbuffered source adapter. It does not resolve source-to-wire
RTP mapping, exact-display Capture semantics, Android metadata availability or
TURN routing. These are required design gates, not optional polish. Approve a
concrete evidence contract and obtain actual phone route results before adopting
this candidate. If exact JPEG bytes remain mandatory, evaluate the distinct
DataChannel transport contract with the same bounded-overload tests.

The original phone-control FAIL remains OPEN. Production Python/UI/APK code was
not changed in this research. The already-running user Gazebo container was not
stopped; no new Docker container, GPU/model worker or paid API was started.
