import { useEffect, useRef, useState } from "preact/hooks";
import { post } from "./api";
import { t } from "./i18n";
import type { State } from "./types";
import { latestFrameReader } from "./latestFrame";

// Preserve the existing one-second browser liveness contract for image transfer.
const LIVE_TIMEOUT_MS = 1000;
const STOP_REASONS: Record<string, string> = {
  command_expired: "Control lease expired. Release the input and arm again.",
  stale_command: "Control update expired in transit. Release the input and arm again.",
  command_connection_lost: "Robot connection lost. Controls locked; reconnect before arming.",
  camera_or_connection_lost: "Camera or connection unavailable. Controls locked.",
  operator_stop: "Stopped by operator. Arm again to control.",
  operator_disconnected: "Control connection closed. Arm again to control.",
};
type CameraImage = { url: string; id: string; capturedAt: string | null };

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
  // This is a lower-bound estimate; the host remains authoritative at receipt.
  const displayedAge = () => {
    const s = latest.current;
    const frame = images.current.get(displayed.current);
    if (!frame?.capturedAt || !s?.camera.captured_at || s.camera.age_s == null) return Infinity;
    const age =
      (Date.parse(s.camera.captured_at) - Date.parse(frame.capturedAt)) / 1000 +
      s.camera.age_s +
      (performance.now() - statusReceivedAt.current) / 1000;
    return Number.isFinite(age) ? Math.max(0, age) : Infinity;
  };
  const displayedFresh = () =>
    !!latest.current?.camera.fresh && displayedAge() < (latest.current?.camera.max_age_s ?? 0);
  const drive = () => {
    if (!epoch.current || !latest.current?.control.owned) return;
    // Fresh status is the admission clock. Never buffer a replay of old intent.
    if (performance.now() - lastDriveAt.current < 120 || socket.current?.bufferedAmount) return;
    if (!displayed.current || !readyImage.current || !displayedFresh()) {
      setControlFailure(t("Displayed image expired. Controls locked; wait for a fresh image."));
      stop();
      return;
    }
    lastDriveAt.current = performance.now();
    send({
      type: "drive",
      epoch: epoch.current,
      sequence: ++sequence.current,
      challenge: latest.current.control.challenge,
      frame_id: displayed.current,
      forward: direction.current[0],
      turn: direction.current[1],
    });
  };
  const hold = (forward: number, turn: number, _immediate = true) => {
    if (!epoch.current) return;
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
      !latest.current?.control.ready ||
      !displayed.current ||
      !readyImage.current ||
      !displayedFresh()
    )
      return;
    pendingArm.current = true;
    armSent.current = false;
    armRequestedAt.current = performance.now();
    setControlFailure("");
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
      ws.onmessage = (event) => {
        const message = JSON.parse(event.data);
        if (message.type === "status") {
          lastStatus = Date.now();
          statusReceivedAt.current = performance.now();
          latest.current = message;
          setState(message);
          setOnline(true);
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
          sequence.current = 0;
          pendingArm.current = false;
          lastDriveAt.current = -Infinity;
          // Ownership status following this ACK authorizes the first drive.
          // A pre-Arm challenge may already have spent two network round trips.
        } else if (message.type === "error") {
          setControlFailure((previous) =>
            message.code === "NOT_CONTROLLER" && previous ? previous : message.message,
          );
          clear();
          onError(message.message);
        }
      };
      ws.onclose = (event) => {
        if (epoch.current || pendingArm.current)
          setControlFailure(
            t("Control connection lost. Controls locked; reconnect and arm again."),
          );
        clear();
        setOnline(false);
        displayed.current = "";
        readyImage.current = false;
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
        Date.now() - lastStatus > LIVE_TIMEOUT_MS &&
        socket.current?.readyState === WebSocket.OPEN
      ) {
        clear();
        setOnline(false);
        socket.current.close();
      }
      if (pendingArm.current && performance.now() - armRequestedAt.current > LIVE_TIMEOUT_MS) {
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

  const frameId = online && state?.camera.available ? state.camera.frame_id : null;
  useEffect(() => {
    if (!paired || !online) return;
    const stream = latestFrameReader(
      async (id, signal) => {
        const response = await fetch("/api/frame.jpg?trigger=" + encodeURIComponent(id), {
          signal,
        });
        const frameId = response.headers.get("X-Frame-Id");
        const capturedAt = response.headers.get("X-Captured-At");
        if (!response.ok || !frameId || !capturedAt)
          throw new Error("Camera frame unavailable or missing source identity/timestamp");
        // MockRobot and RemotePuppyPiClient both construct this project-owned
        // identity as source-session:source-sequence, independent of HTTP order.
        const split = frameId.lastIndexOf(":");
        const session = frameId.slice(0, split);
        const sequenceText = frameId.slice(split + 1);
        if (split < 1 || !/^\d+$/.test(sequenceText) || !Number.isSafeInteger(Number(sequenceText)))
          throw new Error("Camera source identity is invalid");
        return {
          blob: await response.blob(),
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
        };
        images.current.set(next.id, next);
        setImage(next);
      },
      () => {
        displayed.current = "";
        readyImage.current = false;
        setPaintedImage(null);
        if (epoch.current || pendingArm.current) {
          setControlFailure(t("Camera transfer failed. Controls locked; wait for a fresh image."));
          stop();
        }
      },
      LIVE_TIMEOUT_MS,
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
  }, [paired, online]);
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
    moving,
    image,
    paintedImage,
    imageReady: paintedImage !== null && readyImage.current,
    displayedFresh: paintedImage !== null && readyImage.current && displayedFresh(),
    cameraTransfer: reader.current?.metrics() ?? null,
    displayed,
    arm,
    stop,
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
