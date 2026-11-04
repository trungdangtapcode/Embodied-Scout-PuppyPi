import { useEffect, useState } from "preact/hooks";
import { Camera, Maximize, Circle, Square } from "lucide-preact";
import { api, post } from "./api";
import { t } from "./i18n";
import type { Robot } from "./useRobot";
import { saveURL, showExportError } from "./download";
export type Snapshot = { id: string; frame_id: string; captured_at: string };
export type Recording = {
  id: string;
  kind: string;
  started_at: string;
  status: string;
  reason: string | null;
  dropped_events: number;
};
export type RecordOverview = {
  sessions: Recording[];
  active_id: string | null;
  error: string | null;
  used_bytes: number;
  max_bytes: number;
  max_seconds: number;
  sample_period_s: number;
};

export function useRecordings() {
  const [data, setData] = useState<RecordOverview | null>(null),
    [error, setError] = useState("");
  useEffect(() => {
    let closed = false,
      busy = false;
    const load = async () => {
      if (busy) return;
      busy = true;
      try {
        const value = await api<RecordOverview>("/recordings");
        if (!closed) {
          setData(value);
          setError("");
        }
      } catch (e) {
        if (!closed) setError(String(e));
      } finally {
        busy = false;
      }
    };
    void load();
    const timer = setInterval(() => {
      if (!document.hidden) void load();
    }, 1000);
    return () => {
      closed = true;
      clearInterval(timer);
    };
  }, []);
  return { data, error };
}
export function CameraTools({
  robot,
  onSaved,
  onError,
  onRegister,
}: {
  robot: Robot;
  onSaved: (s: Snapshot) => void;
  onError: (s: string) => void;
  onRegister?: () => void;
}) {
  const { data, error } = useRecordings();
  const [busy, setBusy] = useState(false);
  const act = async (work: () => Promise<unknown>) => {
    setBusy(true);
    try {
      await work();
    } catch (e) {
      onError(String(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div class="camera-tools" aria-label={t("Camera tools")}>
      {onRegister && (
        <button onClick={onRegister}>
          <Camera size={16} />
          {t("Register object")}
        </button>
      )}
      <button
        disabled={busy || !robot.displayedFresh}
        onClick={() =>
          void act(async () => {
            robot.stop();
            onSaved(await post<Snapshot>("/captures", { frame_id: robot.displayed.current }));
          })
        }
      >
        <Camera size={16} />
        {t("Capture")}
      </button>
      <button
        disabled={busy || !data}
        aria-pressed={!!data?.active_id}
        onClick={() =>
          void act(() =>
            data?.active_id ? post(`/recordings/${data.active_id}/stop`) : post("/recordings"),
          )
        }
      >
        {data?.active_id ? <Square size={16} /> : <Circle size={16} />}{" "}
        {t(data?.active_id ? "Finish recording" : "Record session")}
      </button>
      <button
        onClick={() =>
          void act(async () => {
            robot.stop();
            if (document.fullscreenElement) await document.exitFullscreen();
            else if (document.documentElement.requestFullscreen)
              await document.documentElement.requestFullscreen();
            else throw new Error(t("Fullscreen is unavailable in this browser."));
          })
        }
      >
        <Maximize size={16} />
        {t("Fullscreen")}
      </button>
      {(error || data?.error) && <small role="alert">{error || data?.error}</small>}
    </div>
  );
}
export function HealthPanel({ robot }: { robot: Robot }) {
  const fps = robot.online ? robot.diagnostics.displayFps : null;
  const state = robot.state;
  const age =
    robot.paintedImage?.capturedAt && state?.camera.captured_at && state.camera.age_s != null
      ? Date.parse(state.camera.captured_at) -
        Date.parse(robot.paintedImage.capturedAt) +
        state.camera.age_s * 1000
      : null;
  return (
    <section class="health-panel">
      <h2>{t("Connection and execution")}</h2>
      <dl class="facts">
        <div>
          <dt>{t("Displayed frame age at host")}</dt>
          <dd>{age == null ? "—" : `${Math.round(Math.max(0, age))} ms`}</dd>
        </div>
        <div>
          <dt>{t("Paint-event rate · last 5 s")}</dt>
          <dd>{fps?.toFixed(2) ?? "—"} FPS</dd>
        </div>
        <div>
          <dt>{t("Source freshness")}</dt>
          <dd>{t(state?.camera.fresh ? "Fresh" : "Unavailable / stale")}</dd>
        </div>
        <div>
          <dt>{t("Control authority")}</dt>
          <dd>{state?.control.reason ?? "—"}</dd>
        </div>
        <div>
          <dt>{t("Command lease")}</dt>
          <dd>{state?.control.lease_s ?? "—"} s</dd>
        </div>
        <div>
          <dt>{t("Adapter acknowledgement")}</dt>
          <dd>{state?.control.last_ack_at ?? "—"}</dd>
        </div>
        <div>
          <dt>{t("Forward / turn limits")}</dt>
          <dd>
            {state?.control.max_forward_cm_s ?? "—"} cm/s ·{" "}
            {state?.control.max_yaw_rad_s?.toFixed(2) ?? "—"} rad/s
          </dd>
        </div>
      </dl>
      <p class="muted">
        {t(
          "Frame age is not end-to-end input latency. Adapter acknowledgement is not measured motion. Battery and one-way network latency are unavailable.",
        )}
      </p>
      <h3>{t("Control diagnostics")}</h3>
      <dl class="facts">
        {(
          [
            ["Input → send", robot.diagnostics.inputToSendMs],
            ["Input → host reply", robot.diagnostics.inputToHostReplyMs],
            ["Input → ACK reply", robot.diagnostics.inputToAdapterReplyMs],
            ["Input → next painted image after ACK", robot.diagnostics.inputToNewPaintMs],
            ["Host admission → adapter ACK", state?.control.trace?.host_to_adapter_ack_ms],
            ["Arm request → reply", robot.diagnostics.armReplyMs],
            ["Image request → body complete", robot.paintedImage?.transferMs],
            ["Image age bound", robot.displayedAgeBoundMs],
            ["Input → measured-shift reply", robot.diagnostics.inputToMotionReplyMs],
            ["Input → post-motion source frame painted", robot.diagnostics.inputToMotionFrameMs],
          ] as const
        ).map(([label, value]) => (
          <div>
            <dt>{t(label)}</dt>
            <dd>{value?.toFixed(1) ?? "—"} ms</dd>
          </div>
        ))}
      </dl>
      <p class="muted">
        {t(
          "Reply times include network and status sampling. The next image after ACK does not prove visible movement. Simulator pose is read-only Gazebo world-state evidence; physical robot motion remains unverified.",
        )}
      </p>
      <button
        class="button secondary"
        onClick={() =>
          void saveURL("/api/control-diagnostics", "scout-control-diagnostics.json").catch(
            showExportError,
          )
        }
      >
        {t("Export control diagnostics")}
      </button>
      <h3>{t("Recent events")}</h3>
      {state?.events.slice(0, 8).map((e) => (
        <p class="health-event" key={e.id}>
          <time>{e.at}</time>
          <strong>{e.kind}</strong>
          <span>{e.message}</span>
        </p>
      ))}
    </section>
  );
}
