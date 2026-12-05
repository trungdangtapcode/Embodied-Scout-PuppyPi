import { useEffect, useRef, useState } from "preact/hooks";
import { api, ApiError, apiPath, post } from "../../shared/api";
import { t } from "../../shared/i18n";
import type { State } from "../../shared/types";
import { frameAgeBound, frameSession, latestFrameReader } from "../../shared/latestFrame";
import { CameraImageDecodeError, decodeCameraImage } from "../camera/decodeCameraImage";
import { DriveDiagnostics } from "./driveDiagnostics";

// Preserve the existing one-second browser liveness contract for image transfer.
const LIVE_TIMEOUT_MS = 1000;
// Configured explicitly by the host profile; no browser-specific safety default.
// Motion goes stale at one second. A monitor socket gets time to recover
// without forcing a reconnect loop on every mobile-network pause.
const RECONNECT_TIMEOUT_MS = 5000;
const DRIVE_REPEAT_MS = 80;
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
  const displayed = useRef("");
  const cameraSession = useRef("");
  const previewPaused = useRef(false);
  const controlWindowMs = () => (latest.current?.control.challenge_window_s ?? LIVE_TIMEOUT_MS / 1000) * 1000;
  const epoch = useRef("");
  const pendingArm = useRef(false);
  const armSentAt = useRef<number | null>(null);
  const armRequestedAt = useRef(0);
  const lastDriveAt = useRef(-Infinity);
  const sequence = useRef(0);
  const direction = useRef([0, 0]);
  const readyImage = useRef(false);
  const send = (message: unknown) => {
    if (socket.current?.readyState === WebSocket.OPEN) socket.current.send(JSON.stringify(message));
  };
  const clear = () => {
    epoch.current = "";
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
  // Host capture clocks only: phone wall-clock skew must never select freshness.
  // Request duration conservatively bounds response transit; the host remains
  // authoritative at action receipt, including any later uplink delay.
  const displayedAge = () => {
    const frame = images.current.get(displayed.current);
    // Same-host response/capture clocks plus a conservative full-request
    // duration. No phone wall clock, and no newer status substitutes its age.
    const age =
      frameAgeBound(frame?.hostAgeAtResponseMs, frame?.transferMs, frame?.bodyReadyAt) / 1000;
    return Number.isFinite(age) ? Math.max(0, age) : Infinity;
  };
  const displayedFresh = () =>
    !!latest.current?.camera.fresh && frameSession(displayed.current) === cameraSession.current &&
    displayedAge() < (latest.current?.camera.max_age_s ?? 0);
  const drive = () => {
    const control = latest.current?.control;
    if (!epoch.current || !control?.owned || socket.current?.readyState !== WebSocket.OPEN ||
        socket.current.bufferedAmount || document.hidden) return;
    const now = performance.now();
    if (control.continuous_drive) {
      if (!direction.current.some(Boolean) ||
          now - statusReceivedAt.current >= (control.drive_challenge_window_s ?? 0) * 1000) return;
    } else if (now - lastDriveAt.current < 120) return;
    if (!displayed.current || !readyImage.current || !displayedFresh()) {
      setControlErrorCode("DISPLAYED_FRAME_EXPIRED");
      setControlFailure(t("Displayed image expired. Controls locked; wait for a fresh image."));
      disarm();
      return;
    }
    lastDriveAt.current = now;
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
  const hold = (forward: number, turn: number, immediate = true) => {
    if (!epoch.current) return;
    if (direction.current[0] === forward && direction.current[1] === turn) return;
    const wasMoving = direction.current.some(Boolean);
    const movingNow = !!(forward || turn);
    diagnostics.current!.begin();
    direction.current = [forward, turn];
    setMoving(movingNow);
    setHeldInput([forward, turn]);
    if (latest.current?.control.continuous_drive) {
      if (!movingNow) {
        // Send zero in order with any already submitted command. No camera or
        // status freshness checks may block a release.
        diagnostics.current!.sent();
        send({
          type: "release", epoch: epoch.current, sequence: ++sequence.current,
          intent_id: diagnostics.current!.intent?.id,
        });
      } else if (!wasMoving && immediate) drive();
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
    let lastStatus = Date.now();
    function connect() {
      lastStatus = Date.now();
      let receivedStatus = false;
      const ws = new WebSocket(
        `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}${apiPath("/live")}`,
      );
      socket.current = ws;
      ws.onopen = () => {
        lastStatus = Date.now();
      };
      ws.onmessage = (event) => {
        if (disposed || socket.current !== ws) return;
        const message = JSON.parse(event.data);
        if (message.type === "status") {
          receivedStatus = true;
          lastStatus = Date.now();
          statusReceivedAt.current = performance.now();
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
          diagnostics.current!.status(message.control.trace);
          if (message.simulation?.fault) {
            if (epoch.current || pendingArm.current) clear();
            return;
          }
          if (
            pendingArm.current &&
            armSentAt.current === null &&
            message.control.ready &&
            readyImage.current &&
            displayedFresh()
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
            if (!message.control.continuous_drive) drive();
          }
        } else if (message.type === "armed") {
          if (!pendingArm.current || document.hidden) {
            send({ type: "disarm" });
            return;
          }
          epoch.current = message.epoch;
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
    const driveRepeat = setInterval(() => {
      if (latest.current?.control.continuous_drive) drive();
    }, DRIVE_REPEAT_MS);
    const heartbeat = setInterval(() => {
      if (
        Date.now() - lastStatus > controlWindowMs() &&
        socket.current?.readyState === WebSocket.OPEN
      ) {
        if (epoch.current || pendingArm.current || direction.current.some(Boolean)) clear();
        setOnline(false);
        if (Date.now() - lastStatus > RECONNECT_TIMEOUT_MS) socket.current.close();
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
    window.addEventListener("blur", blur);
    window.addEventListener("pagehide", blur);
    document.addEventListener("visibilitychange", visibility);
    return () => {
      disposed = true;
      clearTimeout(reconnect);
      clearInterval(driveRepeat);
      clearInterval(heartbeat);
      window.removeEventListener("blur", blur);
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
    const stream = latestFrameReader(
      async (id, signal) => {
        const requestStarted = performance.now();
        const response = await fetch(apiPath("/frame.jpg?trigger=" + encodeURIComponent(id)), {
          signal, cache: "no-store",
        });
        const frameId = response.headers.get("X-Frame-Id");
        const capturedAt = response.headers.get("X-Captured-At");
        const hostSent = response.headers.get("X-Host-Sent-Unix-Ms");
        const hostMonotonic = response.headers.get("X-Host-Sent-Monotonic-Ms");
        if (!response.ok || !frameId || !capturedAt)
          throw new Error("Camera frame unavailable or missing source identity/timestamp");
        const hostAgeAtResponseMs =
          hostSent === null ? NaN : Number(hostSent) - Date.parse(capturedAt);
        if (!Number.isFinite(hostAgeAtResponseMs) || hostAgeAtResponseMs < 0)
          throw new Error("Camera host response/capture clock is unavailable or inconsistent");
        // MockRobot and RemotePuppyPiClient both construct this project-owned
        // identity as source-session:source-sequence, independent of HTTP order.
        const split = frameId.lastIndexOf(":");
        const session = frameId.slice(0, split);
        const sequenceText = frameId.slice(split + 1);
        if (split < 1 || !/^\d+$/.test(sequenceText) || !Number.isSafeInteger(Number(sequenceText)))
          throw new Error("Camera source identity is invalid");
        const blob = await response.blob();
        const bodyReadyAt = performance.now();
        return {
          blob,
          ...await decodeCameraImage(blob, frameId, signal),
          hostAgeAtResponseMs,
          bodyReadyAt,
          transferMs: bodyReadyAt - requestStarted,
          hostClock: hostMonotonic !== null && Number.isFinite(Number(hostMonotonic))
            ? { sentAtMs: Number(hostMonotonic), requestStartedAtMs: requestStarted } : undefined,
          capturedAt,
          frameId,
          order: { session, sequence: Number(sequenceText) },
        };
      },
      (frame) => {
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
        if (epoch.current || pendingArm.current) {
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
    return () => {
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
  const currentImageFresh = imageReady && displayedFresh();
  const canArm = !armed && !arming && online && !state?.simulation?.fault &&
    !!state?.control.ready && currentImageFresh && !state.control.armed;
  return {
    state,
    online,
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
      if (id === displayed.current)
        diagnostics.current!.painted(id, images.current.get(id)?.capturedAt);
    },
    moving,
    image,
    paintedImage,
    imageReady,
    displayedFresh: currentImageFresh,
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
