import { useEffect, useRef, useState } from "preact/hooks";
import { post } from "./api";
import { t } from "./i18n";
import type { State } from "./types";
import { latestFrameReader } from "./latestFrame";
import { DriveDiagnostics, frameAgeBound } from "./driveDiagnostics";

// Preserve the existing one-second browser liveness contract for image transfer.
const LIVE_TIMEOUT_MS = 1000;
// Configured explicitly by the host profile; no browser-specific safety default.
// Motion goes stale at one second. A monitor socket gets time to recover
// without forcing a reconnect loop on every mobile-network pause.
const RECONNECT_TIMEOUT_MS = 5000;
const STOP_REASONS: Record<string, string> = {
  command_expired: "Control lease expired. Release the input and arm again.",
  stale_command: "Control update expired in transit. Release the input and arm again.",
  command_connection_lost: "Robot connection lost. Controls locked; reconnect before arming.",
  camera_or_connection_lost: "Camera or connection unavailable. Controls locked.",
  operator_stop: "Stopped by operator. Arm again to control.",
  operator_disconnected: "Control connection closed. Arm again to control.",
};
type CameraImage = {
  url: string;
  id: string;
  capturedAt: string | null;
  transferMs?: number;
  hostAgeAtResponseMs?: number;
  bodyReadyAt?: number;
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
  const previewPaused = useRef(false);
  const controlWindowMs = () => (latest.current?.control.challenge_window_s ?? LIVE_TIMEOUT_MS / 1000) * 1000;
  const epoch = useRef("");
  const pendingArm = useRef(false);
  const armSent = useRef(false);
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
    armSent.current = false;
    direction.current = [0, 0];
    setArmed(false);
    setArming(false);
    setHeldInput([0, 0]);
    setMoving(false);
  };
  const stop = () => {
    clear();
    // One ordered channel prevents a delayed duplicate stop from revoking a
    // newly armed session. The host lease expires if the live channel stalls.
    if (socket.current?.readyState === WebSocket.OPEN) send({ type: "stop" });
    else if (paired)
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
    !!latest.current?.camera.fresh && displayedAge() < (latest.current?.camera.max_age_s ?? 0);
  const drive = () => {
    if (!epoch.current || !latest.current?.control.owned) return;
    // Fresh status is the admission clock. Never buffer a replay of old intent.
    if (performance.now() - lastDriveAt.current < 120 || socket.current?.bufferedAmount) return;
    if (!displayed.current || !readyImage.current || !displayedFresh()) {
      setControlErrorCode("DISPLAYED_FRAME_EXPIRED");
      setControlFailure(t("Displayed image expired. Controls locked; wait for a fresh image."));
      stop();
      return;
    }
    lastDriveAt.current = performance.now();
    diagnostics.current!.sent();
    send({
      type: "drive",
      epoch: epoch.current,
      sequence: ++sequence.current,
      challenge: latest.current.control.challenge,
      frame_id: displayed.current,
      forward: direction.current[0],
      turn: direction.current[1],
      intent_id: diagnostics.current!.intent?.id,
    });
  };
  const hold = (forward: number, turn: number, _immediate = true) => {
    if (!epoch.current) return;
    if (direction.current[0] === forward && direction.current[1] === turn) return;
    diagnostics.current!.begin();
    direction.current = [forward, turn];
    setMoving(!!(forward || turn));
    setHeldInput([forward, turn]);
    // Coalesce input until the next fresh status, including neutral release.
    // Explicit Stop remains immediate on its independent ordered message.
  };
  const arm = () => {
    if (
      epoch.current ||
      pendingArm.current ||
      performance.now() - statusReceivedAt.current > controlWindowMs() ||
      !latest.current?.control.ready ||
      !displayed.current ||
      !readyImage.current ||
      !displayedFresh()
    )
      return;
    pendingArm.current = true;
    diagnostics.current!.resetForArm();
    armSent.current = false;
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
      const ws = new WebSocket(
        `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/live`,
      );
      socket.current = ws;
      ws.onopen = () => {
        lastStatus = Date.now();
      };
      ws.onmessage = (event) => {
        const message = JSON.parse(event.data);
        if (message.type === "status") {
          lastStatus = Date.now();
          statusReceivedAt.current = performance.now();
          latest.current = message;
          setState(message);
          setOnline(true);
          diagnostics.current!.status(message.control.trace);
          if (
            pendingArm.current &&
            !armSent.current &&
            message.control.ready &&
            readyImage.current &&
            displayedFresh()
          ) {
            armSent.current = true;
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
            drive();
          }
        } else if (message.type === "armed") {
          if (!pendingArm.current || document.hidden) {
            send({ type: "stop" });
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
          setControlErrorCode((previous) =>
            message.code === "NOT_CONTROLLER" && previous ? previous : message.code,
          );
          setControlFailure((previous) =>
            message.code === "NOT_CONTROLLER" && previous
              ? previous
              : `${message.code}: ${
                  message.code === "NOT_CONTROLLER" && STOP_REASONS[message.control_reason]
                    ? t(STOP_REASONS[message.control_reason])
                    : message.message
                }`,
          );
          clear();
          onError(message.message);
        }
      };
      ws.onclose = (event) => {
        if (epoch.current || pendingArm.current) {
          setControlErrorCode("CONTROL_CONNECTION_LOST");
          setControlFailure(
            t("Control connection lost. Controls locked; reconnect and arm again."),
          );
        }
        clear();
        setOnline(false);
        if (event.code === 1008 && !disposed) {
          onExpired();
          return;
        }
        if (!disposed) reconnect = setTimeout(connect, 1500);
      };
    }
    connect();
    const heartbeat = setInterval(() => {
      if (
        Date.now() - lastStatus > controlWindowMs() &&
        socket.current?.readyState === WebSocket.OPEN
      ) {
        if (epoch.current || pendingArm.current || direction.current.some(Boolean)) clear();
        setOnline(false);
        if (Date.now() - lastStatus > RECONNECT_TIMEOUT_MS) socket.current.close();
      }
      if (pendingArm.current && performance.now() - armRequestedAt.current > controlWindowMs()) {
        setControlErrorCode("ARM_TIMEOUT");
        setControlFailure(t("Arm acknowledgement timed out. Controls remain locked."));
        stop();
      }
    }, 120);
    const blur = () => {
      if (epoch.current || pendingArm.current) stop();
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
        await fetch("/api/control-observations", {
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
            error_code: controlErrorCode || null,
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
  }, [paired, controlErrorCode]);

  const frameId = online && state?.camera.available ? state.camera.frame_id : null;
  useEffect(() => {
    if (!paired) return;
    const stream = latestFrameReader(
      async (id, signal) => {
        const requestStarted = performance.now();
        const response = await fetch("/api/frame.jpg?trigger=" + encodeURIComponent(id), {
          signal,
        });
        const frameId = response.headers.get("X-Frame-Id");
        const capturedAt = response.headers.get("X-Captured-At");
        const hostSent = response.headers.get("X-Host-Sent-Unix-Ms");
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
          hostAgeAtResponseMs,
          bodyReadyAt,
          transferMs: bodyReadyAt - requestStarted,
          capturedAt,
          frameId,
          order: { session, sequence: Number(sequenceText) },
        };
      },
      (frame) => {
        // Keep the painted URL alive until its replacement actually decodes.
        for (const [id, old] of images.current) {
          if (id !== displayed.current) {
            URL.revokeObjectURL(old.url);
            images.current.delete(id);
          }
        }
        const next = {
          url: URL.createObjectURL(frame.blob),
          id: frame.id,
          capturedAt: frame.capturedAt,
          hostAgeAtResponseMs: frame.hostAgeAtResponseMs,
          transferMs: frame.transferMs,
          bodyReadyAt: frame.bodyReadyAt,
        };
        images.current.set(next.id, next);
        setImage(next);
      },
      () => {
        // Retain the last complete image and its original age. A failed
        // replacement is not evidence that the painted image disappeared.
        if (epoch.current || pendingArm.current) {
          setControlErrorCode("CAMERA_TRANSFER_FAILED");
          setControlFailure(t("Camera transfer failed. Controls locked; wait for a fresh image."));
          stop();
        }
      },
      () => Math.max(LIVE_TIMEOUT_MS, controlWindowMs()),
      2,
    );
    reader.current = stream;
    return () => {
      stream.close();
      reader.current = null;
      displayed.current = "";
      readyImage.current = false;
      setPaintedImage(null);
      setImage(null);
      for (const old of images.current.values()) URL.revokeObjectURL(old.url);
      images.current.clear();
    };
  }, [paired]);
  useEffect(() => {
    if (frameId && !previewPaused.current) reader.current?.offer(frameId);
  }, [frameId, paired, online]);

  return {
    state,
    online,
    armed,
    arming,
    heldInput,
    controlFailure,
    controlErrorCode,
    diagnostics: diagnostics.current.snapshot(),
    displayedAgeBoundMs: Number.isFinite(displayedAge()) ? displayedAge() * 1000 : null,
    imagePainted: (id: string) => {
      if (id === displayed.current)
        diagnostics.current!.painted(id, images.current.get(id)?.capturedAt);
    },
    moving,
    image,
    paintedImage,
    imageReady: paintedImage !== null && readyImage.current,
    displayedFresh: paintedImage !== null && readyImage.current && displayedFresh(),
    cameraTransfer: reader.current?.metrics() ?? null,
    displayed,
    arm,
    stop,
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
      if (!loaded) return;
      displayed.current = id;
      readyImage.current = true;
      setPaintedImage(loaded);
      for (const [otherId, old] of images.current) {
        if (otherId !== id) {
          URL.revokeObjectURL(old.url);
          images.current.delete(otherId);
        }
      }
    },
    imageFailed: () => {
      displayed.current = "";
      readyImage.current = false;
      setPaintedImage(null);
      if (epoch.current || pendingArm.current) stop();
    },
  };
}
export type Robot = ReturnType<typeof useRobot>;
