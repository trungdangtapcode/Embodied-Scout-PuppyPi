# WebRTC research and proposed PuppyPi integration

Date: 2026-11-03. Status: **component research executed; production method not
selected or implemented.** The user requested WebRTC research before deciding
between transports. This document does not authorize changing the current app,
Capture semantics, freshness/lease limits or source implementation.

**Recommendation:** investigate actual aiortc RTP video as the main candidate
for Internet monitoring, with a bounded original-source adapter and explicit
frame-lineage mapping. Run a read-only physical-phone connectivity probe first.
Do not replace the app merely because an upstream video example plays locally.
The [HTTP phone failures](research/2026-11-03-phone-followup/report.md) remain FAIL;
the [camera WSS candidate](38-camera-stream-revision-proposal.md) remains a separate
unapproved proposal.

![Proposed signaling/media/control deployment](research/2026-11-03-webrtc/architecture.png)

## What is real now

Actual aiortc author source was cloned at tag `1.15.0`, revision
`a1dc5e2546aa7f51a92860f358192590559d7225`, BSD-3-Clause, under ignored
`.upstream/aiortc-1.15.0/`. Installed source in `.venv-webrtc/` supplies the actual
WebRTC/ICE/DTLS/SRTP/SCTP and original codec implementations. No GPU or training
is involved. Source acquisition, inspection and component results are in the
[execution report](research/2026-11-03-webrtc/report.md).

The untouched upstream `examples/webcam/webcam.py` ran on CPU, negotiated VP8
with Chromium and displayed 960×720 video. A diagnostic wrapper directly imported
and called that upstream example to replay a recording of genuine Gazebo RGB.
The browser received per-frame `rtpTimestamp`. Those are local/same-host replay
results, not live-room timestamps, physical-phone measurements or integrated
robot control. The original `datachannel-filexfer` entry points transferred a
232,576-byte artifact with identical input/output SHA-256; that is a reliable
component example, not a qualified live image transport.

The host acquired server-reflexive UDP ICE candidates using both Cloudflare and
Google STUN endpoints. This demonstrates outbound STUN response on this host;
it cannot establish host-to-phone routing, NAT type, remote firewall behavior,
TURN availability or a working selected candidate pair on the user's network.

## Why WebRTC may fit better

WebRTC has original RTP packetization, media codecs, loss feedback and browser
media playback; these are already implemented by aiortc/libav and the WebView
engine. Native RTP media avoids requiring a separate HTTP request for each JPEG.
It can use UDP paths and codecs that reuse information between frames.
[aiortc's API](https://aiortc.readthedocs.io/en/stable/api.html) exposes the genuine
peer connection and tracks; its [webcam example](https://github.com/aiortc/aiortc/tree/1.15.0/examples/webcam)
is the executed component starting point.

This is a reason to measure WebRTC, not a guaranteed latency result. Encoders,
jitter buffers, retransmission and decoding can still create delay. An overloaded
source adapter or an ordered data channel can still accumulate stale work.
The current control channel also remains constrained by the 0.45-second challenge
and command lease. Faster video cannot repair control RTT above that budget.
Measure both routes before deciding whether a later explicit control-transport
revision is necessary; never raise leases to hide that separate bottleneck.

## HTTPS tunnel is signaling, not the media route

The current `trycloudflare.com` URL can serve the app and SDP signaling.
[Cloudflare's published-service documentation](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/routing-to-tunnel/protocols/)
describes HTTP forwarding and separate non-HTTP client arrangements. It is not
a browser-facing RTP/UDP or TURN service. This implies a separate reachable media
path is required for this deployment; an HTTP offer/answer returning 200 does
not mean WebRTC media connected.

ICE tries available candidates. STUN discovers an observed address; it does not
relay the video. A direct route must actually work from both peers. Where it does
not, an explicitly configured TURN deployment provides a relay.
[The WebRTC project's TURN guide](https://webrtc.org/getting-started/turn-server)
describes why remote peers commonly need it. Cloudflare's
[Realtime TURN product](https://developers.cloudflare.com/realtime/turn/) is
separate from Tunnel and has its own credentials and billing. Self-hosted TURN
also needs a reachable public host, explicit credentials and firewall/port
configuration; running it only behind this HTTP tunnel does not solve traversal.
No paid TURN service was created or charged during this research.

Preferred candidate order for evaluation is direct UDP when available and
explicit TURN/UDP when needed. TURN/TCP or TLS is a separately recorded supported
connectivity candidate, with congestion/head-of-line risks; success there is not
evidence of the same latency as UDP. ICE candidate selection inside one declared
WebRTC profile is normal protocol behavior, not an implicit HTTP camera fallback.
An unavailable required route fails visibly.

## Framework choice and direct reuse

| Candidate | What was inspected/executed | Fit and remaining work |
| --- | --- | --- |
| aiortc 1.15.0 | Pinned original source; original webcam/browser example and codec tests executed; original relay and file-transfer entry points exercised | Best first candidate for this Python host and source-frame integration. Needs bounded source track, actual frame-lineage hook, phone/ICE and lifecycle validation |
| MediaMTX v1.21.3 | Source cloned/pinned at `9540cb6c1d9f1e9351fcc4ded3afc249ffff22bc`; original WebRTC deployment, WHEP and config inspected; **not run** | Strong reusable streaming gateway if publishing encoded RTSP/RTP becomes the project boundary. Extra publisher/server/auth/frame-lineage integration today; source inspection alone does not qualify it |
| Binary camera WSS | Separate earlier design, no production implementation | Preserves JPEG byte identity and current tunnel deployment, but remains TCP and needs explicit credits/deadlines; no inherent codec adaptation |

Do not build a custom RTP/ICE stack in project Python. Import the actual upstream
peer connection, codec, relay and lifecycle interfaces. Any upstream edits must
be minimal reviewed patches, source-pinned and compared to unmodified behavior.
MediaMTX is an alternative, not an automatic substitute when aiortc fails.

## Codec and source scheduling findings

Original CPU encoders were run on 60 recorded genuine Gazebo frames at 960×720,
with explicit 5 FPS playback timestamps. VP8 encode P95 was 17.15 ms; H.264 was
8.47 ms in this small static-scene probe. Payload totals were approximately
1.826 MB and 0.221 MB respectively, excluding transport overhead. Different
encoder defaults and a mostly static scene make this **not a quality-matched
codec benchmark**, nor evidence of moving-scene bitrate, hardware capacity or
phone latency. VP8 was actually negotiated in the browser experiments; H.264
browser/hardware negotiation has not been established here.

![Actual codec component results](research/2026-11-03-webrtc/codec-probe.png)

A two-second stalled-consumer probe against the original `MediaRelay` confirms
its default `buffered=True` consumer accumulated 60 frames. Its next frame still
had PTS 3,000 after the stall. The original `buffered=False` subscriber instead
returned PTS 180,000, i.e. the current source slot in that probe. The upstream
webcam example uses the default buffered subscriber. **Do not copy that default
into a live-control path.** Use the original unbuffered interface where applicable,
and an explicit latest-value source contract before encoder input. This is a
configuration revision to be included in the agreed implementation, not a claim
that the executed upstream example already has production overload discipline.

One original sender loop awaits source receive and CPU encoding before the next
frame. That serial structure does not establish bounds on every downstream
queue, transport buffer or decoder. Define and instrument each separately.

## Signaling failure found during the phone probe

The first phone revision-2 test created repeated offers. The wrapper's one-peer
admission correctly rejected an extra request with HTTP 429, but the original
client always called `response.json()` on the plain-text error. The phone showed
`Unexpected token R` from `Research peer limit...`. That is a diagnostic-client
error, not proof that WebRTC media failed. Revision 3 disables repeated Start and
checks signaling HTTP status explicitly.

A separate browser ICE timing probe found a server-reflexive candidate in about
33 ms but gathering completion only after **39.9 seconds**. The original example
waits for completion before sending its offer. Consequently the 20-second test
window could close before an offer was sent. This is connection initialization
latency; it is not video frame service time or accumulating live video delay.

The production candidate must use actual trickle ICE: send the initial SDP as
soon as local description is established, forward subsequent candidates with
explicit connection-generation ownership, queue a bounded number until the remote
description is ready, and mark end-of-candidates explicitly. aiortc exposes the
actual `addIceCandidate` API; its outgoing gathering path must also be reviewed
and adapted using verified upstream interfaces rather than assumed browser parity.
Neither suppress late candidates silently nor claim complete routing from the
first candidate. Reconnect cancels the previous generation, not its replacement.

A **diagnostic-only revision 4** instead submits the actual candidates already
present after a two-second window, selecting Cloudflare STUN explicitly. It does
not provide full trickle or all candidate paths. The original client source is
preserved; the generated client/patch and result are retained in raw artifacts.
This bounded snapshot is for isolating the startup problem, not an approved
production signaling simplification or a new delivery gate.

## Exact frame identity and Capture are blocking design decisions

The current app can pin the exact displayed JPEG byte payload for Capture. RTP
video adds lossy compression and color conversion. Decoded VP8/H.264 pixels are
not the same bytes or necessarily the same pixels as the original JPEG; the
executed paired codec probes confirm this. A screenshot must not silently be
presented as the original source image, or the original JPEG as an exact screenshot
of the decoded video.

Also, assigning source `VideoFrame.pts` does not expose its final RTP timestamp.
Original `RTCRtpSender._run_rtp` adds a per-sender random 32-bit origin to the
encoded timestamp. The current public aiortc API does not expose a source-frame
ID/final-wire-RTP mapping callback. A reliable side message containing only
source PTS does not automatically solve that mapping.

The browser's [video-frame callback](https://developer.mozilla.org/en-US/docs/Web/API/HTMLVideoElement/requestVideoFrameCallback)
may return `rtpTimestamp`, `receiveTime` and estimated capture information.
Chromium in this research returned the first two but not `captureTime`; none is
proof that every Android WebView provides them. Browser `captureTime`, when
present, is an estimate; preserve the source clock for authoritative gate checks.
Never select the newest host metadata merely because a video callback occurred.

Two concrete possible contracts:

| Contract | Required implementation | Scope/change |
| --- | --- | --- |
| **A: RTP preview + source-linked capture** (recommended candidate for bandwidth) | Bounded mapping `(stream generation, SSRC, final RTP timestamp) -> original frame ID/capture clock/source SHA`; actual compositor callback resolves displayed source. Capture labels source JPEG and optional decoded-view snapshot as distinct artifacts | Requires **explicit agreement** to revise exact-display-byte Capture semantics. Point/box tracking needs the exact decoded anchor or a separately selected original source image; source resolution equality is insufficient |
| **B: WebRTC DataChannel carries original JPEG** | Original SCTP/DTLS transport with unordered partial reliability; bounded chunks/reassembly, hashes, frame TTL, decode mailbox and congestion admission | Preserves current exact-JPEG evidence contract; still JPEG bandwidth and custom transport policy. Original reliable file-transfer example only proves bytes can traverse a DataChannel, not the proposed live profile |

For A, propose a minimal **observational** upstream hook at packetization to
publish source/encoded timestamp and final SSRC/RTP timestamp. It must leave
packet bytes, timestamp generation, codec choice, scoring and scheduling semantics
unchanged. Use a bounded nonblocking ledger; no inference or network send in the
hook. Pin source and retain a reviewed patch; compare original/patched RTP payloads
and codec output on paired input with controlled randomness. The hook is only a
proposal; it was not applied. Mapping loss, overflow, unknown timestamps, wrap
ambiguity or unsupported WebView metadata must fail the dependent action.

For B, `ordered=False` and one of `maxPacketLifeTime` or `maxRetransmits` are real
upstream/browser options. They are not application end-to-end deadlines and do
not remove the need for a capture-age check. Inspect negotiated maximum message
size, use bounded chunks (e.g. <=16 KiB), discard incomplete expired images, cap
reassembly to two frames and one pending decoded candidate. Account for
`bufferedAmount`; it does not include every OS/network buffer.
[Browser channel documentation](https://developer.mozilla.org/en-US/docs/Web/API/WebRTC_API/Using_data_channels)
warns about large-message blocking. No silent switch to reliable lossless replay
or HTTP is permitted when the declared live profile fails.

## Proposed integration boundary and acceptance plan

This plan applies only after the user chooses a concrete contract; research
approval alone does not approve A's changed evidence semantics or B's custom
scheduler. Runtime remains unchanged now.

1. **Read-only phone route proof.** Original aiortc webcam source plus bounded
   diagnostic wrapper, recorded Gazebo input, public HTTPS signaling, receive-only
   browser. No robot control. Collect actual WebView version, connected/failed ICE,
   selected pair/protocol, RTP callback availability and decode statistics. If
   no route connects, record FAIL; then provision an explicitly agreed TURN path.
2. **Bounded native source adapter.** Poll/notify original Gazebo RGB into one
   replaceable latest slot. Do not replay a recording or reconstruct a room as a
   live substitute. Limit to one peer initially, 960×720 and the stated 5 Hz
   source offer; do not claim higher camera rate from decoder callbacks.
3. **Evidence linkage.** Implement and compare A's source/RTP hook or B's actual
   byte-preserving frame envelopes. Test unknown/wrapped/out-of-order IDs, lost
   metadata, codec/resolution changes and stale captures. Add versioned profile
   and source/session generation, preserve historical records and qualifications.
4. **Control/lifecycle integration.** Keep independent control WSS initially.
   Measure challenge age, application RTT and authoritative frame age at every
   action receipt. Camera failure stops dependent motion; no reconnect rearm.
   Screen lock, pause, native dialogs, background and process loss retain existing
   stop behavior. A single successful receive-only WebView does not qualify these.
5. **Overload/fault tests.** Slow source, encoder, network, decoder and metadata;
   random packet loss; missing ACK; source pause; disconnect/restart and cancellation
   races. Bound source pending work, encoded age, metadata ledger, byte buffers,
   number of peers and cleanup. Old work must not become a catch-up stream.
6. **Actual-phone full run.** At least five minutes, 20 deliberate hold/release/Stop
   actions and 20 captures on the intended network; no failed required action
   from stale frame/authority within the qualified envelope. Verify real Gazebo
   displacement, source lineage, saved artifact identity and stopping separately
   from accepted commands. Plot time windows, p50/p95/max and all failures.
7. If video passes but control RTT still exceeds existing leases, keep overall
   control FAIL and research a separate, explicitly approved control DataChannel
   profile. WebRTC video does not authorize that change or a larger lease.

The APK need not necessarily be rebuilt for host-served receive-only WebRTC,
but that is conditional on actual WebView support and the deployed native shell.
Do not claim this phone supports RTP metadata, capture or lifecycle before the
physical probe and integrated tests pass. Receive-only does not require inventing
camera permission requests; Phone Observer capture remains a distinct workflow.

## Actual-phone probe outcome

After fixing repeated Start and separating the ICE startup wait, the phone
(Android 12 / WebView 156) supplied actual telemetry. Both API functions exist,
but the captured revision-4 state was still ICE checking / DTLS new with zero
transport bytes and zero painted frames, no nominated candidate pair. It is not
a working phone video demonstration. The captured interval is short and the
final timed report did not arrive, so no exact NAT/firewall cause is established.
Do not claim the play/pause AbortError is the sole reason no video arrived.
The read-only endpoint was stopped after evidence preservation.

The next test needs full trickle candidate exchange and an explicitly configured
TURN-capable route. Coturn source/config was acquired/inspected, not deployed;
Cloudflare Realtime TURN is a separate managed option with credentials and billing.
The user was asked about existing TURN/VPS/account availability; no paid resources
were provisioned. Keep source-lineage and Capture contract approval separate from
connectivity setup.

## Decision status

Proceed first with read-only phone/ICE evidence and choose the evidence contract.
Do not yet replace HTTP in the production app. A is the main video candidate;
B remains concrete if exact-JPEG capture is mandatory. Neither is a delivered fix.
The research example, recorded-source manifests, pinned source inspection and
component evidence are available in the linked report. No TURN credentials,
billable service, production media endpoint or native APK migration was created.
