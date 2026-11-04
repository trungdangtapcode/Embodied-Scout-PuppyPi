import { useEffect, useRef, useState } from "preact/hooks";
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
import { Select } from "./UIControls";
import { HealthPanel } from "./ConsoleTools";
import { TelemetryPlot } from "./TelemetryPlot";
import { saveURL } from "./download";
import { t } from "./i18n";
import type { Robot } from "./useRobot";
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
    pageSize,
    setPageSize,
    skipped,
  } = useTelemetrySession();
  const [event, setEvent] = useState<RecordRow | null>(null);
  const [signal, setSignal] = useState("camera");
  const [windowSeconds, setWindowSeconds] = useState(60);
  const root = useRef<HTMLDialogElement>(null);
  const selectedSession = overview?.sessions.find((s) => s.id === session);
  const live = session === LIVE_SESSION;
  useEffect(() => {
    root.current!.showModal();
    return () => root.current?.close();
  }, []);
  const chooseSession = (ident: string) => {
    setSession(ident);
    setPageAfter(-1);
    setEvent(null);
    setPaused(false);
  };
  const fail = (e: unknown) => setError(String(e));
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
      ? points(hostRows, (p) => (p.camera?.age_s == null ? null : p.camera.age_s * 1000))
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
    try {
      await saveURL(
        `/api/telemetry/sessions/${session}/export?after=${(records[0]?.ordinal ?? 0) - 1}&limit=${Math.max(1, records.length)}`,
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
      const response = await fetch("/api/telemetry/import", {
        method: "POST",
        body: file,
        signal: AbortSignal.timeout(10000),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.error?.message || data.detail || `HTTP ${response.status}`);
      chooseSession(data.id);
      setRevision((v) => v + 1);
      setTab("Sessions");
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
        <button class="button danger" onClick={() => robot.stop()}>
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
            onClick={() => setTab(v)}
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
              {t("History")} · {stamp(s.started_ns)} · {s.origin} · {s.status}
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
      {error && (
        <div class="telemetry-error" role="alert">
          {error}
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
                      src={`/api/telemetry/sessions/${session}/image?frame_id=${encodeURIComponent(active.frame_id)}`}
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
                      setTab("Signals");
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
              <button disabled={live || !records.length} onClick={() => void doExport()}>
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
                </div>
                <button
                  onClick={() => {
                    chooseSession(s.id);
                    setTab("Signals");
                  }}
                >
                  {t("Inspect session")}
                </button>
                {s.status !== "recording" && (
                  <button
                    onClick={() => {
                      if (confirm(t("Delete this telemetry session and its retained images?")))
                        void fetch(`/api/telemetry/sessions/${s.id}`, { method: "DELETE" })
                          .then((r) => {
                            if (!r.ok) throw new Error(`HTTP ${r.status}`);
                            chooseSession(LIVE_SESSION);
                            setRevision((v) => v + 1);
                          })
                          .catch(fail);
                    }}
                  >
                    {t("Delete")}
                  </button>
                )}
                <details>
                  <summary>{t("Source manifest summary")}</summary>
                  <pre>{JSON.stringify(s.manifest, null, 2)}</pre>
                  <button
                    onClick={() =>
                      void saveURL(
                        `/api/telemetry/sessions/${s.id}`,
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
