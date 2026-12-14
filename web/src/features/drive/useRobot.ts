import { useEffect, useRef, useState } from "preact/hooks";
import { api, ApiError, apiPath, post } from "../../shared/api";
import { t } from "../../shared/i18n";
import type { State } from "../../shared/types";
import { frameAgeBound, frameSession, latestFrameReader } from "../../shared/latestFrame";
import { CameraImageDecodeError } from "../camera/decodeCameraImage";
import { operatorFrameSource } from "../camera/operatorFrameSource";
import { DriveDiagnostics } from "./driveDiagnostics";
import { useBeforeDeadline } from "./useBeforeDeadline";

// Fallback only. The current operator window sets the longer image and Arm budgets.
const LIVE_TIMEOUT_MS = 1000;
// Transport liveness is separate from the shorter host control deadlines.
const RECONNECT_TIMEOUT_MS = 5000;
const MIN_CONTINUOUS_DRIVE_INTERVAL_MS = 80;
const CAMERA_POLL_MS = 300;
const STOP_REASONS: Record<string, string> = {
  commissioning_burst_ended: "Drive limit reached. Release the input, then arm again.",
  command_expired: "Control lease expired.",
  stale_command: "Control update expired in transit.",
  command_connection_lost: "Robot connection lost. Controls locked; reconnect before arming.",
  camera_or_connection_lost: "Camera or connection unavailable. Controls locked.",
  operator_stop: "Stopped by operator. Arm again to control.",
  operator_disconnected: "Control connection closed. Arm again to control.",
  camera_source_changed: "Camera restarted. Wait for a fresh image, then arm again.",
};
type CameraImage = {
  url: string;
  release: () => void;
  id: string;
  capturedAt: string | null;
  transferMs?: number;
  hostAgeAtResponseMs?: number;
  bodyReadyAt?: number;
  hostClock?: { sentAtMs: number; requestStartedAtMs: number };
};

export function useRobot(
  paired: boolean,
  onError: (message: string) => void,
  onExpired: () => void,
) {
  const [state, setState] = useState<State | null>(null);
  const [online, setOnline] = useState(false);
  const [controlUpdatesDelayed, setControlUpdatesDelayed] = useState(false);
  const [armed, setArmed] = useState(false);
  const [arming, setArming] = useState(false);
  const [heldInput, setHeldInput] = useState([0, 0]);
  const [controlFailure, setControlFailure] = useState("");
  const [controlErrorCode, setControlErrorCode] = useState("");
  const [cameraDecodeError, setCameraDecodeError] = useState(false);
  const displayedErrorCode = cameraDecodeError ? "CAMERA_DECODE_FAILED" : controlErrorCode;
  const diagnostics = useRef<DriveDiagnostics | null>(null);
  if (!diagnostics.current) diagnostics.current = new DriveDiagnostics();
  const [image, setImage] = useState<CameraImage | null>(null);
  const [paintedImage, setPaintedImage] = useState<CameraImage | null>(null);
  const images = useRef(new Map<string, CameraImage>());
  const reader = useRef<ReturnType<typeof latestFrameReader> | null>(null);
  const [moving, setMoving] = useState(false);
  const socket = useRef<WebSocket | null>(null);
  const latest = useRef<State | null>(null);
  const statusReceivedAt = useRef(0);
  const hostClockOffset = useRef({ earliest: -Infinity, latest: Infinity });
  const armUplinkMs = useRef(0);
  const displayed = useRef("");
  const cameraSession = useRef("");
  const previewPaused = useRef(false);
  const controlWindowMs = () => (latest.current?.control.challenge_window_s ?? LIVE_TIMEOUT_MS / 1000) * 1000;
  const statusDeadline = () => {
    const control = latest.current?.control;
    if (!control?.continuous_drive) return statusReceivedAt.current + controlWindowMs();
    const issued = control.challenge_issued_host_monotonic_ms;
    if (typeof issued !== "number" || !Number.isFinite(issued)) return -Infinity;
    const windowMs = (control.drive_challenge_window_s ?? 0) * 1000;
    return Math.min(statusReceivedAt.current, issued + hostClockOffset.current.earliest - armUplinkMs.current) +
      windowMs;
  };
  const motionStatusCurrent = (now: number) => now < statusDeadline();
  const epoch = useRef("");
  const pendingArm = useRef(false);
  const armSentAt = useRef<number | null>(null);
  const armRequestedAt = useRef(0);
  const lastDriveAt = useRef(-Infinity);
  const sentForHold = useRef("");
  const sequence = useRef(0);
  const direction = useRef([0, 0]);
  const readyImage = useRef(false);
  const send = (message: unknown) => {
    if (socket.current?.readyState === WebSocket.OPEN) socket.current.send(JSON.stringify(message));
  };
  const clear = () => {
    epoch.current = "";
    armUplinkMs.current = 0;
    pendingArm.current = false;
    armSentAt.current = null;
    direction.current = [0, 0];
    setArmed(false);
    setArming(false);
    setHeldInput([0, 0]);
    setMoving(false);
  };
  const disarm = () => {
    clear();
    send({ type: "disarm" });
  };
  const cameraDecodeFailed = () => {
    readyImage.current = false;
    setCameraDecodeError(true);
    if (epoch.current || pendingArm.current) disarm();
  };
  const emergencyStop = () => {
    clear();
    // STOP uses the independent robot-scoped HTTP path. The host invalidates
    // challenges and motion authority under its lock before admitting new input.
    void post("/stop").catch(() =>
      onError(t("Connection lost: the stop request could not be confirmed.")),
    );
  };
  // Phone wall-clock skew must never select freshness. The host validates
  // the same frame again at action receipt, including the actual uplink.
  const displayedAge = (now = performance.now()) => {
    const frame = images.current.get(displayed.current);
    return frameAgeBound(frame?.hostAgeAtResponseMs, frame?.transferMs, frame?.bodyReadyAt, now) / 1000;
  };
  const imageDeadline = (now: number) => {
    if (!latest.current?.camera.fresh || frameSession(displayed.current) !== cameraSession.current)
      return -Infinity;
    return now + (latest.current.camera.max_age_s - displayedAge(now)) * 1000;
  };
  const displayedFresh = (now = performance.now()) => now < imageDeadline(now);
  // Use the send path's existing budget for the first press too. An Arm
  // reply can arrive when the painted ID has almost expired on the uplink.
  const frameSendDeadline = (now: number) =>
    imageDeadline(now) - (latest.current?.control.continuous_drive ? armUplinkMs.current : 0);
  // A failed browser GET can outlive a release. Only retain an existing
  // session when the adapter has acknowledged zero for this exact input.
  // A fresh paint is still required for the next press.
  const confirmedNeutral = () => {
    const control = latest.current?.control;
    if (!epoch.current || direction.current.some(Boolean) || !control?.continuous_drive ||
        !control.owned || !control.ready || !latest.current?.camera.fresh ||
        !motionStatusCurrent(performance.now()) || !control.stop_acknowledged ||
        control.command.vx_cm_s !== 0 || control.command.yaw_rate_rad_s !== 0) return false;
    return sequence.current === 0 || (
      control.trace?.last_ack_sequence === sequence.current &&
      control.trace.intent_id === diagnostics.current!.intent?.id
    );
  };
  const drive = () => {
    const control = latest.current?.control;
    if (!epoch.current || !control?.owned || socket.current?.readyState !== WebSocket.OPEN ||
        socket.current.bufferedAmount || document.hidden) return;
    const now = performance.now();
    if (control.continuous_drive) {
      if (!direction.current.some(Boolean) || !motionStatusCurrent(now) ||
          now - lastDriveAt.current < MIN_CONTINUOUS_DRIVE_INTERVAL_MS)
        return;
    } else if (now - lastDriveAt.current < 120) return;
    if (!displayed.current || !readyImage.current || !displayedFresh(now)) {
      setControlErrorCode("DISPLAYED_FRAME_EXPIRED");
      setControlFailure(t("Displayed image expired. Controls locked; wait for a fresh image."));
      disarm();
      return;
    }
    // The frame can expire on the same uplink as the challenge. Skip this
    // sample if the measured trip would outlive it. Nothing is queued.
    if (now >= frameSendDeadline(now)) return;
    // An accepted command already lasts beyond this image when the lease
    // covers its full lifetime. Repeating the same input and image on every
    // status can leave expired copies ahead of a fresh frame on a slow link.
    if (control.continuous_drive && sentForHold.current === displayed.current &&
        control.lease_s >= (latest.current?.camera.max_age_s ?? Infinity)) return;
    lastDriveAt.current = now;
    sentForHold.current = displayed.current;
    diagnostics.current!.sent();
    send({
      type: "drive",
      epoch: epoch.current,
      sequence: ++sequence.current,
      challenge: control.challenge,
      frame_id: displayed.current,
      forward: direction.current[0],
      turn: direction.current[1],
      intent_id: diagnostics.current!.intent?.id,
    });
  };
  const hold = (forward: number, turn: number) => {
    if (!epoch.current) return;
    if (direction.current[0] === forward && direction.current[1] === turn) return;
    const movingNow = !!(forward || turn);
    const control = latest.current?.control;
    const now = performance.now();
    if (movingNow && control?.continuous_drive && (
      !motionStatusCurrent(now) ||
      (!direction.current.some(Boolean) && (!readyImage.current || now >= frameSendDeadline(now)))
    )) return;
    diagnostics.current!.begin();
    sentForHold.current = "";
    direction.current = [forward, turn];
    setMoving(movingNow);
    setHeldInput([forward, turn]);
    if (latest.current?.control.continuous_drive) {
      if (movingNow) {
        // A fresh owned challenge is already available on most presses.
        // Use it now instead of losing short holds between two status packets.
        drive();
      } else {
        // Send zero in order with any already submitted command. No camera or
        // status freshness checks may block a release.
        diagnostics.current!.sent();
        send({
          type: "release", epoch: epoch.current, sequence: ++sequence.current,
          intent_id: diagnostics.current!.intent?.id,
        });
      }
    }
  };
  const arm = () => {
    if (
      epoch.current ||
      pendingArm.current ||
      performance.now() - statusReceivedAt.current > controlWindowMs() ||
      latest.current?.simulation?.fault ||
      !latest.current?.control.ready ||
      !displayed.current ||
      !readyImage.current ||
      !displayedFresh()
    )
      return;
    pendingArm.current = true;
    diagnostics.current!.resetForArm();
    armSentAt.current = null;
    armRequestedAt.current = performance.now();
    setControlFailure("");
    setControlErrorCode("");
    setArming(true);
  };

  useEffect(() => {
    if (!paired) return;
    let disposed = false;
    let reconnect: ReturnType<typeof setTimeout>;
    let lastStatus = performance.now();
    function connect() {
      lastStatus = performance.now();
      hostClockOffset.current = { earliest: -Infinity, latest: Infinity };
      armUplinkMs.current = 0;
      let receivedStatus = false;
      const ws = new WebSocket(
        `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}${apiPath("/live")}`,
      );
      socket.current = ws;
      ws.onopen = () => {
        lastStatus = performance.now();
      };
      ws.onmessage = (event) => {
        if (disposed || socket.current !== ws) return;
        const message = JSON.parse(event.data);
        if (message.type === "status") {
          // Let the same event's Arm, drive or release go out first. This
          // receipt only frees a status slot on this particular connection.
          if (Number.isSafeInteger(message.status_seq)) {
            queueMicrotask(() => {
              if (!disposed && socket.current === ws && ws.readyState === WebSocket.OPEN)
                ws.send(JSON.stringify({ type: "status_seen", status_seq: message.status_seq }));
            });
          }
          receivedStatus = true;
          lastStatus = performance.now();
          statusReceivedAt.current = lastStatus;
          const source = message.camera.available && message.camera.frame_id
            ? frameSession(message.camera.frame_id) : "";
          if (source && source !== cameraSession.current) {
            const changed = !!cameraSession.current;
            cameraSession.current = source;
            readyImage.current = false;
            reader.current?.selectSession(source);
            if (changed && (epoch.current || pendingArm.current)) clear();
          }
          latest.current = message;
          setState(message);
          setOnline(true);
          setControlUpdatesDelayed(!motionStatusCurrent(lastStatus));
          diagnostics.current!.status(message.control.trace);
          if (message.simulation?.fault) {
            if (epoch.current || pendingArm.current) clear();
            return;
          }
          if (
            pendingArm.current &&
            armSentAt.current === null &&
            message.control.ready &&
            motionStatusCurrent(lastStatus) &&
            readyImage.current &&
            displayedFresh() &&
            // Reserve the last measured socket trip for this one unsent Arm.
            // A better image can arrive while the request is pending. Never
            // retry a sent request or substitute the latest notification ID.
            (!message.control.continuous_drive || !Number.isFinite(message.status_rtt_ms) ||
              displayedAge() * 1000 + message.status_rtt_ms < message.camera.max_age_s * 1000)
          ) {
            armSentAt.current = performance.now();
            send({
              type: "arm",
              challenge: message.control.challenge,
              frame_id: displayed.current,
            });
          }
          if (!message.control.owned && epoch.current) {
            setControlFailure(
              STOP_REASONS[message.control.reason]
                ? t(STOP_REASONS[message.control.reason])
                : t("Controls stopped: {reason}", { reason: message.control.reason }),
            );
            setControlErrorCode(message.control.reason);
            clear();
          } else if (epoch.current && message.control.owned) {
            setArming(false);
            setArmed(true);
            // Use the challenge just received, without waiting for a
            // separate timer or spending the remainder of an older tick.
            drive();
          }
        } else if (message.type === "armed") {
          if (!pendingArm.current || document.hidden) {
            send({ type: "disarm" });
            return;
          }
          epoch.current = message.epoch;
          if (armSentAt.current !== null && Number.isFinite(message.ack_host_monotonic_ms) &&
              Number.isFinite(hostClockOffset.current.latest)) {
            armUplinkMs.current = Math.max(
              0, message.ack_host_monotonic_ms + hostClockOffset.current.latest - armSentAt.current,
            );
          }
          diagnostics.current!.armReply = performance.now() - armRequestedAt.current;
          sequence.current = 0;
          pendingArm.current = false;
          lastDriveAt.current = -Infinity;
          // Ownership status following this ACK authorizes the first drive.
          // A pre-Arm challenge may already have spent two network round trips.
        } else if (message.type === "error") {
          // Before an Arm acknowledgement, errors for motion on this ordered
          // socket belong to the previous epoch. The host still validates Arm.
          if (pendingArm.current && (message.action === "drive" || message.action === "release")) return;
          if (message.code === "NOT_CONTROLLER") {
            if (latest.current?.simulation?.fault) return;
            const reason = message.control_reason;
            const cause = STOP_REASONS[reason];
            // In-flight rejections after a lock must not mask its cause.
            setControlErrorCode((previous) => previous || (cause ? reason : message.code));
            setControlFailure((previous) => previous || (cause ? t(cause) : `${message.code}: ${message.message}`));
            clear();
            return;
          }
          setControlErrorCode(message.code);
          setControlFailure(`${message.code}: ${message.message}`);
          clear();
        }
      };
      ws.onclose = async (event) => {
        if (disposed || socket.current !== ws) return;
        if (epoch.current || pendingArm.current) {
          setControlErrorCode("CONTROL_CONNECTION_LOST");
          setControlFailure(
            t("Control connection lost. Controls locked; reconnect and arm again."),
          );
        }
        clear();
        setOnline(false);
        if (event.code === 1008) {
          onExpired();
          return;
        }
        if (!receivedStatus && event.code === 1006) {
          // A rejected upgrade hides its HTTP status from the WebSocket client.
          try {
            await api("/session", { cache: "no-store", signal: AbortSignal.timeout(LIVE_TIMEOUT_MS) });
          } catch (error) {
            if (disposed || socket.current !== ws) return;
            if (error instanceof ApiError && error.status === 401) {
              onExpired();
              return;
            }
          }
        }
        if (!disposed && socket.current === ws) reconnect = setTimeout(connect, 1500);
      };
    }
    connect();
    const heartbeat = setInterval(() => {
      const ageMs = performance.now() - statusReceivedAt.current;
      const control = latest.current?.control;
      if (performance.now() - lastStatus > RECONNECT_TIMEOUT_MS &&
          socket.current?.readyState === WebSocket.OPEN) {
        socket.current.close();
      }
      if (ageMs > controlWindowMs()) setControlUpdatesDelayed(true);
      if (epoch.current) {
        // An idle continuous session may survive a short status gap. New
        // input waits for current status, and an interrupted hold is revoked.
        const expired = control?.continuous_drive
          ? direction.current.some(Boolean) && ageMs >= (control.drive_challenge_window_s ?? 0) * 1000
          : ageMs > controlWindowMs();
        if (expired) {
          setControlErrorCode("CONTROL_UPDATES_DELAYED");
          setControlFailure(t("Control updates were delayed. Release the input and arm again."));
          disarm();
        }
      }
      // Time spent waiting locally for fresh status cannot consume the Arm
      // reply budget. The host still validates the challenge, frame and lease.
      const armPhaseStarted = armSentAt.current ?? armRequestedAt.current;
      if (pendingArm.current && performance.now() - armPhaseStarted > controlWindowMs()) {
        setControlErrorCode("ARM_TIMEOUT");
        setControlFailure(t("Arm acknowledgement timed out. Controls remain locked."));
        disarm();
      }
    }, 120);
    const blur = () => {
      if (epoch.current || pendingArm.current) disarm();
    };
    const visibility = () => {
      if (document.hidden) blur();
    };
    const offline = () => socket.current?.close();
    window.addEventListener("blur", blur);
    window.addEventListener("offline", offline);
    window.addEventListener("pagehide", blur);
    document.addEventListener("visibilitychange", visibility);
    return () => {
      disposed = true;
      clearTimeout(reconnect);
      clearInterval(heartbeat);
      window.removeEventListener("blur", blur);
      window.removeEventListener("offline", offline);
      window.removeEventListener("pagehide", blur);
      document.removeEventListener("visibilitychange", visibility);
      clear();
      socket.current?.close();
    };
  }, [paired]);

  useEffect(() => {
    if (!paired) return;
    let reporting = false;
    let disposed = false;
    let controller: AbortController | null = null;
    const timer = setInterval(async () => {
      const connection = latest.current?.control.diagnostic_connection_id;
      if (reporting || disposed || document.hidden || !connection) return;
      reporting = true;
      controller = new AbortController();
      const deadline = setTimeout(() => controller?.abort(), 2000);
      const d = diagnostics.current!,
        s = d.snapshot(),
        camera = reader.current?.metrics();
      try {
        await fetch(apiPath("/control-observations"), {
          method: "POST",
          signal: controller.signal,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            client_id: d.clientId,
            connection_id: connection,
            intent_id: s.intentId,
            command_session_id: latest.current?.control.trace?.command_session_id ?? null,
            user_agent: navigator.userAgent.slice(0, 512),
            elapsed_ms: performance.now() - d.started,
            display_fps: s.displayFps,
            painted_frame_id: d.lastPaintId,
            input_to_send_ms: s.inputToSendMs,
            input_to_host_reply_ms: s.inputToHostReplyMs,
            input_to_adapter_reply_ms: s.inputToAdapterReplyMs,
            input_to_new_paint_ms: s.inputToNewPaintMs,
            arm_reply_ms: s.armReplyMs,
            status_gap_ms: performance.now() - statusReceivedAt.current,
            camera_in_flight: camera?.inFlight ?? 0,
            camera_pending: camera?.pending ?? 0,
            camera_replacements: camera?.replacements ?? 0,
            error_code: displayedErrorCode || null,
            image_transfer_ms: images.current.get(displayed.current)?.transferMs ?? null,
            image_age_bound_ms: Number.isFinite(displayedAge()) ? displayedAge() * 1000 : null,
            input_to_motion_reply_ms: s.inputToMotionReplyMs,
            input_to_motion_frame_ms: s.inputToMotionFrameMs,
          }),
        });
      } catch {
        /* Best-effort diagnostics never renew/retry motion or block Stop. */
      } finally {
        clearTimeout(deadline);
        reporting = false;
      }
    }, 1000);
    return () => {
      disposed = true;
      clearInterval(timer);
      controller?.abort();
    };
  }, [paired, displayedErrorCode]);

  const frameId = online && state?.camera.available ? state.camera.frame_id : null;
  useEffect(() => {
    if (!paired) return;
    let lastRead = -Infinity;
    const read = operatorFrameSource();
    const stream = latestFrameReader(
      async (id, signal, identify) => {
        lastRead = performance.now();
        return read(id, displayed.current, signal, identify);
      },
      (frame) => {
        if (frame.hostClock) {
          // Request start precedes the host timestamp, body receipt follows it.
          // Intersect recent bounds on the two monotonic clocks. The server
          // still validates every command and its actual challenge age.
          const { sentAtMs, requestStartedAtMs } = frame.hostClock;
          const earliest = Math.max(hostClockOffset.current.earliest, requestStartedAtMs - sentAtMs);
          const latest = Math.min(hostClockOffset.current.latest, frame.bodyReadyAt - sentAtMs);
          hostClockOffset.current = earliest <= latest
            ? { earliest, latest }
            : { earliest: requestStartedAtMs - sentAtMs, latest: frame.bodyReadyAt - sentAtMs };
        }
        // Keep the painted URL alive until its replacement actually decodes.
        for (const [id, old] of images.current) {
          if (id !== displayed.current) {
            old.release();
            images.current.delete(id);
          }
        }
        const next = {
          url: frame.url,
          release: frame.release,
          id: frame.id,
          capturedAt: frame.capturedAt,
          hostAgeAtResponseMs: frame.hostAgeAtResponseMs,
          transferMs: frame.transferMs,
          bodyReadyAt: frame.bodyReadyAt,
          hostClock: frame.hostClock,
        };
        images.current.set(next.id, next);
        setImage(next);
      },
      (error) => {
        if (error instanceof CameraImageDecodeError) {
          const split = error.frameId.lastIndexOf(":");
          const failedSequence = Number(error.frameId.slice(split + 1));
          const currentSequence = Number(displayed.current.slice(displayed.current.lastIndexOf(":") + 1));
          if (displayed.current && frameSession(displayed.current) === frameSession(error.frameId)
            && failedSequence <= currentSequence) return;
          cameraDecodeFailed();
          return;
        }
        // Retain the last complete image and its original age. A failed
        // replacement is not evidence that the painted image disappeared.
        // The other HTTP read may already have painted a newer, usable image.
        if ((epoch.current || pendingArm.current) && (!readyImage.current || !displayedFresh()) &&
            !confirmedNeutral()) {
          setControlErrorCode("CAMERA_TRANSFER_FAILED");
          setControlFailure(t("Camera transfer failed. Controls locked; wait for a fresh image."));
          disarm();
        }
      },
      () => Math.max(LIVE_TIMEOUT_MS, controlWindowMs()),
      2,
    );
    if (cameraSession.current) stream.selectSession(cameraSession.current);
    reader.current = stream;
    // Status and camera travel over independent connections. A stalled
    // WebSocket must not leave the camera idle when HTTP is still usable.
    const poll = window.setInterval(() => {
      if (!document.hidden && !previewPaused.current && socket.current?.readyState === WebSocket.OPEN &&
          latest.current?.camera.available && performance.now() - lastRead >= CAMERA_POLL_MS)
        stream.pollLatest();
    }, CAMERA_POLL_MS / 2);
    return () => {
      window.clearInterval(poll);
      stream.close();
      reader.current = null;
      cameraSession.current = "";
      displayed.current = "";
      readyImage.current = false;
      setCameraDecodeError(false);
      setPaintedImage(null);
      setImage(null);
      for (const old of images.current.values()) old.release();
      images.current.clear();
    };
  }, [paired]);
  useEffect(() => {
    if (frameId && !previewPaused.current) reader.current?.offer(frameId);
  }, [frameId, paired, online]);

  const hostReason = state?.control.reason ?? "";
  const hostFailure = !arming && !state?.control.armed && state?.control.stop_acknowledged &&
    hostReason && hostReason !== "operator_stop" && hostReason !== "operator_disconnected"
    ? STOP_REASONS[hostReason] : undefined;
  const imageReady = paintedImage !== null && readyImage.current;
  const now = performance.now();
  const withinImageAge = useBeforeDeadline(imageDeadline(now));
  const starting = armed && !moving && state?.control.continuous_drive;
  const withinSendBudget = useBeforeDeadline(starting ? frameSendDeadline(now) : Infinity);
  const withinStatusBudget = useBeforeDeadline(starting ? statusDeadline() : Infinity);
  const currentImageFresh = imageReady && withinImageAge;
  const canArm = !armed && !arming && online && !controlUpdatesDelayed && !state?.simulation?.fault &&
    !!state?.control.ready && currentImageFresh && !state.control.armed;
  return {
    state,
    online,
    controlUpdatesDelayed: controlUpdatesDelayed || !withinStatusBudget,
    armed,
    arming,
    canArm,
    heldInput,
    controlFailure: cameraDecodeError
      ? t("Camera image could not be decoded. Controls locked; wait for a fresh image.")
      : controlFailure || (hostFailure ? t(hostFailure) : ""),
    controlErrorCode: displayedErrorCode || (hostFailure ? hostReason : ""),
    diagnostics: diagnostics.current.snapshot(),
    displayedAgeBoundMs: Number.isFinite(displayedAge()) ? displayedAge() * 1000 : null,
    imagePainted: (id: string) => {
      if (id !== displayed.current) return;
      diagnostics.current!.painted(id, images.current.get(id)?.capturedAt);
      // Resample after the browser's paint callback. Never replay a gesture
      // cleared by release, loss of freshness or a navigation change.
      if (latest.current?.control.continuous_drive && direction.current.some(Boolean)) drive();
    },
    moving,
    image,
    paintedImage,
    imageReady,
    displayedFresh: currentImageFresh,
    driveFrameReady: currentImageFresh && withinSendBudget,
    cameraTransfer: reader.current?.metrics() ?? null,
    displayed,
    arm,
    disarm,
    emergencyStop,
    recoverControl: async () => {
      clear();
      await post("/control/recover");
      setControlFailure("");
      setControlErrorCode("");
    },
    hold,
    pausePreview: (paused: boolean) => {
      previewPaused.current = paused;
      if (!paused && latest.current?.camera.frame_id)
        reader.current?.offer(latest.current.camera.frame_id);
    },
    imageLoaded: (id: string) => {
      const loaded = images.current.get(id);
      if (!loaded || image?.id !== id || id === displayed.current ||
          frameSession(id) !== cameraSession.current) return;
      displayed.current = id;
      readyImage.current = true;
      setCameraDecodeError(false);
      setPaintedImage(loaded);
      for (const [otherId, old] of images.current) {
        if (otherId !== id) {
          old.release();
          images.current.delete(otherId);
        }
      }
    },
    imageFailed: (id: string) => {
      const failed = images.current.get(id);
      if (!failed || image?.id !== id) return;
      failed.release();
      images.current.delete(id);
      if (displayed.current === id) {
        displayed.current = "";
        setPaintedImage(null);
      }
      setImage(images.current.get(displayed.current) ?? null);
      cameraDecodeFailed();
    },
  };
}
export type Robot = ReturnType<typeof useRobot>;
