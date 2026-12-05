import { apiPath } from "../../shared/api";
import { useEffect, useLayoutEffect, useRef, useState } from "preact/hooks";
import {
  Activity,
  X,
  Pause,
  Play,
  RefreshCw,
  Download,
  Upload,
  Square,
  ChevronRight,
} from "lucide-preact";
import { Select } from "../../shared/UIControls";
import { TelemetryPlot } from "./TelemetryPlot";
import { useArchiveDelete } from "./useArchiveDelete";
import { saveURL, showExportError } from "../../shared/download";
import { t } from "../../shared/i18n";
import type { Robot } from "../drive/useRobot";
import "./telemetry.css";
import {
  LIVE_SESSION,
  useTelemetrySession,
  type Payload,
  type RecordRow,
} from "./useTelemetrySession";

type View = "Signals" | "Events" | "Processes" | "Sessions" | "Connection";
const stamp = (ns: number) => new Date(ns / 1e6).toLocaleTimeString("en-GB");

export function TelemetryConsole({ robot, onClose }: { robot: Robot; onClose: () => void }) {
  const [tab, setTab] = useState<View>("Signals");
  const {
    overview,
    livePage,
    ageMs,
    archiveError,
    session,
    setSession,
    records,
    error,
    setError,
    paused,
    setPaused,
    more,
    setPageAfter,
    setRevision,
    refreshOverview,
    archiveActionsCurrent,
    pageSize,
    setPageSize,
    skipped,
  } = useTelemetrySession();
  const [event, setEvent] = useState<RecordRow | null>(null);
  const [signal, setSignal] = useState("camera");
  const [windowSeconds, setWindowSeconds] = useState(60);
  const [archiveUnavailable, setArchiveUnavailable] = useState(false);
  const root = useRef<HTMLDialogElement>(null);
  const selection = useRef({ id: session, listed: false });
  const selectedSession = overview?.sessions.find((s) => s.id === session);
  const live = session === LIVE_SESSION;
  const canExport = Boolean(selectedSession && records.length);
  useEffect(() => {
    root.current!.showModal();
    return () => root.current?.close();
  }, []);
  const chooseSession = (ident: string) => {
    selection.current = { id: ident, listed: overview?.sessions.some((row) => row.id === ident) ?? false };
    setSession(ident);
    setPageAfter(-1);
    setEvent(null);
    setPaused(false);
    setArchiveUnavailable(false);
  };
  useLayoutEffect(() => {
    const current = selection.current;
    if (!overview || current.id === LIVE_SESSION) return;
    if (overview.sessions.some((row) => row.id === current.id)) {
      current.listed = true;
    } else if (current.listed) {
      chooseSession(LIVE_SESSION);
      setArchiveUnavailable(true);
    }
  }, [overview]);
  const fail = (e: unknown) => setError(String(e));
  const archiveDelete = useArchiveDelete({
    refreshOverview,
    onDeleted: (ident) => {
      if (selection.current.id === ident) chooseSession(LIVE_SESSION);
    },
  });
  const openTab = (next: View) => {
    if (next === "Sessions") refreshOverview();
    else archiveDelete.cancel();
    setTab(next);
  };
  const origin =
    (live ? livePage?.started_ns : null) ||
    selectedSession?.manifest.original_session_started_ns ||
    selectedSession?.started_ns ||
    records[0]?.received_ns ||
    0;
  const seconds = (r: RecordRow) => (r.received_ns - origin) / 1e9;
  const end = records.length ? seconds(records[records.length - 1]) : 0;
  const range: [number, number] | null = records.length
    ? [
        Math.max(seconds(records[0]), windowSeconds ? end - windowSeconds : seconds(records[0])),
        end,
      ]
    : null;
  const hostRows = records.filter((r) => r.kind === "host").slice(-240);
  const clientRows = records.filter((r) => r.kind === "client").slice(-240);
  const points = (
    source: RecordRow[],
    field: (p: Payload) => number | null,
  ): [number, number | null][] => source.map((r) => [seconds(r), field(r.payload)]);
  const first =
    signal === "camera"
      ? points(hostRows, (p) =>
          p.connected === false || p.camera?.age_s == null ? null : p.camera.age_s * 1000)
      : points(clientRows, (p) => p.input_to_adapter_reply_ms ?? null);
  const second =
    signal === "camera"
      ? points(clientRows, (p) => p.display_fps ?? null)
      : points(hostRows, (p) => p.control?.trace?.host_to_adapter_ack_ms ?? null);
  const resources = live
    ? livePage?.resources
    : [...records].reverse().find((r) => r.kind === "resources")?.payload;
  const workers: Payload[] = live ? livePage?.workers || [] : resources?.workers || [];
  const events = records.filter(
    (r) =>
      ["event", "gap", "collector_error"].includes(r.kind) ||
      (r.kind === "client" && r.payload.error_code),
  );
  const active = event && records.find((r) => r.ordinal === event.ordinal);
  const doExport = async () => {
    if (!canExport) return;
    try {
      await saveURL(
        apiPath(`/telemetry/sessions/${session}/export?after=${(records[0]?.ordinal ?? 0) - 1}&limit=${Math.max(1, records.length)}`),
        "scout-telemetry.mcap",
      );
    } catch (e) {
      fail(e);
    }
  };
  const importFile = async (file: File) => {
    if (file.size > 16 * 1024 * 1024) {
      fail(t("Telemetry import exceeds 16 MiB."));
      return;
    }
    try {
      const response = await fetch(apiPath("/telemetry/import"), {
        method: "POST",
        body: file,
        signal: AbortSignal.timeout(10000),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.error?.message || data.detail || `HTTP ${response.status}`);
      chooseSession(data.id);
      setRevision((v) => v + 1);
      openTab("Sessions");
    } catch (e) {
      fail(e);
    }
  };
  return (
    <dialog
      ref={root}
      class="telemetry-console"
      aria-label={t("Telemetry Console")}
      onCancel={onClose}
    >
      <header class="telemetry-header">
        <Activity size={20} />
        <div>
          <h2>{t("Telemetry Console")}</h2>
          <small>SCOUT / {t("Signals, events and execution history")}</small>
        </div>
        <button class="button danger" onClick={robot.emergencyStop}>
          <Square size={16} />
          {t("STOP")}
        </button>
        <button class="icon-button" aria-label={t("Close telemetry")} onClick={onClose}>
          <X />
        </button>
      </header>
      <nav class="telemetry-tabs" aria-label={t("Telemetry views")}>
        {(["Signals", "Events", "Processes", "Sessions", "Connection"] as View[]).map((v) => (
          <button
            class={v === tab ? "selected" : ""}
            aria-pressed={v === tab}
            onClick={() => openTab(v)}
          >
            {t(v)}
          </button>
        ))}
      </nav>
      <div class="telemetry-toolbar">
        <Select
          aria-label={t("Telemetry session")}
          value={session}
          onChange={(e) => chooseSession(e.currentTarget.value)}
        >
          <option value={LIVE_SESSION}>{t("Live · current diagnostics")}</option>
          {overview?.sessions.map((s) => (
            <option value={s.id}>
              {t("History")} · {stamp(s.started_ns)} · {s.origin} ·{" "}
              {s.status === "recording" && (livePage?.finalizing_id ?? overview.finalizing_id) === s.id
                ? t("Finalizing archive") : s.status}
            </option>
          ))}
        </Select>
        <button
          aria-label={t(paused ? "Resume telemetry" : "Pause telemetry")}
          aria-pressed={paused}
          onClick={() => setPaused((v) => !v)}
        >
          {paused ? <Play size={16} /> : <Pause size={16} />}
        </button>
        <button
          aria-label={t("Refresh telemetry")}
          onClick={() => {
            setPaused(false);
            setRevision((v) => v + 1);
          }}
        >
          <RefreshCw size={16} />
        </button>
        <span class="telemetry-state" data-sample-ns={livePage?.current?.received_ns}>
          {t(paused ? "Paused" : live ? "Live" : "History")} · {records.length} {t("records")}
          {live && !paused && (
            <span>
              {" "}
              ·{" "}
              {ageMs == null
                ? t("No current sample")
                : `${Math.round(ageMs)} ms · ${t(ageMs > 2000 ? "Stale" : "Current")}`}
            </span>
          )}
        </span>
      </div>
      {live && !paused && livePage?.current?.connected === false && (
        <div class="telemetry-note telemetry-notice" role="status">
          {t("Robot camera disconnected.")}
        </div>
      )}
      {(archiveError || (live && livePage?.error)) && (
        <div class="telemetry-error" role="alert">
          {t(
            livePage?.recording === false
              ? "Recording unavailable; Live is independent."
              : "Archive / collector warning; Live is independent.",
          )}{" "}
          {livePage?.error || archiveError}
        </div>
      )}
      {(error || archiveDelete.error) && (
        <div class="telemetry-error" role="alert">
          {archiveDelete.error ? t(archiveDelete.error) : error}
        </div>
      )}
      {archiveUnavailable && (
        <div class="telemetry-note telemetry-notice" role="status">
          {t("The selected archive is no longer available. Showing Live telemetry.")}
        </div>
      )}
      <div class="telemetry-body">
        {tab === "Signals" && (
          <>
            <div class="telemetry-signal-tools">
              <Select
                aria-label={t("Signal group")}
                value={signal}
                onChange={(e) => setSignal(e.currentTarget.value)}
              >
                <option value="camera">{t("Camera freshness and display rate")}</option>
                <option value="control">{t("Control acknowledgement latency")}</option>
              </Select>
              <Select
                aria-label={t("Plot time window")}
                value={windowSeconds}
                onChange={(e) => setWindowSeconds(Number(e.currentTarget.value))}
              >
                <option value="60">60 s</option>
                <option value="15">15 s</option>
                <option value="0">{t("Whole page")}</option>
              </Select>
            </div>
            <div class="telemetry-plots">
              <TelemetryPlot
                title={t(signal === "camera" ? "Camera source age at host" : "Input → ACK reply")}
                unit="ms"
                points={first}
                syncKey={session}
                marker={event ? seconds(event) : null}
                windowSeconds={windowSeconds}
                range={range}
              />
              <TelemetryPlot
                title={t(
                  signal === "camera"
                    ? "Displayed frame event rate"
                    : "Host admission → adapter ACK",
                )}
                unit={signal === "camera" ? "FPS" : "ms"}
                points={second}
                syncKey={session}
                marker={event ? seconds(event) : null}
                windowSeconds={windowSeconds}
                range={range}
              />
            </div>
            {!records.length && (
              <p class="telemetry-empty">{t("Waiting for recorded telemetry…")}</p>
            )}
            {!!records.length && !clientRows.length && (
              <p class="telemetry-note">
                {t(
                  "No client reports in this page. FPS and input reply measurements are unavailable.",
                )}
              </p>
            )}
            <p class="telemetry-note">
              {t(
                "Host receipt time axis · client durations stay separate · drag to zoom, touch to inspect · raw samples, no averaging",
              )}
            </p>
          </>
        )}
        {tab === "Events" && (
          <div class="telemetry-events">
            <div class="telemetry-event-list">
              {!events.length && <p>{t("No events in this page.")}</p>}
              {events.map((r) => (
                <button
                  class={active?.ordinal === r.ordinal ? "selected" : ""}
                  onClick={() => setEvent(r)}
                >
                  <time>{stamp(r.received_ns)}</time>
                  <strong>{r.payload.kind || r.payload.error_code || r.kind}</strong>
                  <span>{r.payload.message || r.payload.reason || ""}</span>
                  <ChevronRight size={16} />
                </button>
              ))}
            </div>
            <aside class="telemetry-event-detail">
              {active ? (
                <>
                  <strong>{t("Original frame reference")}</strong>
                  {active.sha256 && active.frame_id ? (
                    <img
                      src={apiPath(`/telemetry/sessions/${session}/image?frame_id=${encodeURIComponent(active.frame_id)}`)}
                      alt={t("Original telemetry frame")}
                    />
                  ) : (
                    <p>
                      {t(
                        live
                          ? "Live includes frame references; inspect History for retained images."
                          : "Not recorded",
                      )}
                    </p>
                  )}
                  <small>{active.frame_id || t("No source frame")}</small>
                  <button
                    onClick={() => {
                      setPaused(true);
                      setWindowSeconds(0);
                      openTab("Signals");
                    }}
                  >
                    {t("Locate on signals")}
                  </button>
                  <pre>{JSON.stringify(active.payload, null, 2)}</pre>
                </>
              ) : (
                <p>{t("Select an event to inspect its original evidence.")}</p>
              )}
            </aside>
          </div>
        )}
        {tab === "Processes" && (
          <div class="telemetry-scroll">
            <p class="telemetry-note">
              {t(
                "Original psutil · owned host processes only · CPU can exceed 100% across cores · first sample unavailable",
              )}
            </p>
            <table>
              <thead>
                <tr>
                  {["Process", "PID", "CPU", "RSS", "Threads", "State"].map((s) => (
                    <th>{t(s)}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {resources?.processes?.map((p: Payload) => (
                  <tr>
                    <td>
                      {p.role}
                      <small>
                        {p.name} · {p.started_unix_s}
                      </small>
                    </td>
                    <td>{p.pid}</td>
                    <td>{p.cpu_percent == null ? "—" : `${p.cpu_percent.toFixed(1)}%`}</td>
                    <td>
                      {p.rss_bytes == null ? "—" : `${(p.rss_bytes / 1048576).toFixed(1)} MiB`}
                    </td>
                    <td>{p.threads ?? "—"}</td>
                    <td>{p.error || p.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!resources && <p>{t("No process sample in this page.")}</p>}
            <p class="telemetry-note">
              {t(
                "Pi, GPU and Docker container collectors: unavailable. Camera/control threads share the host PID.",
              )}
            </p>
            <h3>{t("Worker heartbeats")}</h3>
            {workers.length ? (
              workers.map((w) => (
                <p>
                  {w.worker} · {w.status} · {w.heartbeat_age_s.toFixed(1)} s ·{" "}
                  {w.error_code || w.error_json || ""}
                  {w.latest_job && (
                    <small>
                      {w.job_scope} · {w.latest_job.status} ·{" "}
                      {w.latest_job.stage || w.latest_job.id}
                    </small>
                  )}
                </p>
              ))
            ) : (
              <p>{t("No worker heartbeat recorded. Opening telemetry does not start models.")}</p>
            )}
          </div>
        )}
        {tab === "Sessions" && (
          <div class="telemetry-scroll">
            <div class="telemetry-session-actions">
              <Select
                aria-label={t("Records per page")}
                value={pageSize}
                onChange={(e) => setPageSize(Number(e.currentTarget.value))}
              >
                {[100, 250, 500, 1000].map((n) => (
                  <option value={n}>
                    {n} {t("records")}
                  </option>
                ))}
              </Select>
              <button disabled={!canExport} onClick={() => void doExport()}>
                <Download size={16} />
                {t("Export this page · MCAP")}
              </button>
              <label class="button">
                <Upload size={16} />
                {t("Import MCAP")}
                <input
                  class="telemetry-file"
                  type="file"
                  accept=".mcap"
                  aria-label={t("Import MCAP")}
                  onChange={(e) => {
                    const f = e.currentTarget.files?.[0];
                    if (f) void importFile(f);
                    e.currentTarget.value = "";
                  }}
                />
              </label>
            </div>
            <p>
              {t(
                "Read-only imports never replay commands. Select a History session to inspect original images or export its raw page. Live has frame references, not retained images.",
              )}
            </p>
            {overview?.sessions.map((s) => (
              <article class="telemetry-session">
                <div>
                  <strong>
                    {stamp(s.started_ns)} · {s.origin}
                  </strong>
                  <small>{s.id}</small>
                  <span>
                    {s.status} · {s.dropped} {t("gaps")} · {(s.bytes / 1048576).toFixed(2)} MiB ·{" "}
                    {s.reason || ""}
                  </span>
                  {s.retained && <span>{t("Retained archive · read-only")}</span>}
                </div>
                <button
                  onClick={() => {
                    chooseSession(s.id);
                    openTab("Signals");
                  }}
                >
                  {t("Inspect session")}
                </button>
                {archiveActionsCurrent && s.status !== "recording" && !s.retained && (
                  <button disabled={archiveDelete.pending} onClick={() => void archiveDelete.remove(s.id)}>
                    {t("Delete")}
                  </button>
                )}
                <details>
                  <summary>{t("Source manifest summary")}</summary>
                  <pre>{JSON.stringify(s.manifest, null, 2)}</pre>
                  <button
                    onClick={() =>
                      void saveURL(
                        apiPath(`/telemetry/sessions/${s.id}`),
                        "scout-telemetry-manifest.json",
                      ).catch(fail)
                    }
                  >
                    {t("Export full source manifest")}
                  </button>
                </details>
              </article>
            ))}
          </div>
        )}
        {tab === "Connection" && (
          <div class="telemetry-scroll">
            <HealthPanel robot={robot} />
          </div>
        )}
      </div>
      <footer class="telemetry-footer">
        <span>
          {t("Archive queue")} {overview?.queue_depth ?? "—"}/{overview?.queue_capacity ?? "—"} ·{" "}
          {overview?.dropped ?? "—"} {t("gaps")}
        </span>
        {live && (
          <span>
            {t("Live admission drops")}: {livePage?.live_dropped ?? "—"} · {t("Ring replacements")}:{" "}
            {livePage?.ring_replaced ?? "—"}
          </span>
        )}
        {!!skipped && (
          <span>
            {skipped} {t("older Live samples omitted; archive availability is separate")}
          </span>
        )}
        <span>{t("Read-only diagnostics · no motion authority")}</span>
        {!live && more && (
          <button onClick={() => setPageAfter(records[records.length - 1]?.ordinal ?? -1)}>
            {t("Next page")}
          </button>
        )}
      </footer>
    </dialog>
  );
}

function HealthPanel({ robot }: { robot: Robot }) {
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
          void saveURL(apiPath("/control-diagnostics"), "scout-control-diagnostics.json").catch(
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
