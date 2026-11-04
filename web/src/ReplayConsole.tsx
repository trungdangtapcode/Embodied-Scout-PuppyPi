import { saveURL, showExportError } from "./download";
import { DisclosureSummary } from "./UIControls";
import { useEffect, useState } from "preact/hooks";
import { api, when } from "./api";
import { t } from "./i18n";
import { useRecordings, type Recording, type Snapshot } from "./ConsoleTools";
type Sample = {
  ordinal: number;
  frame_id?: string;
  captured_at?: string;
  sampled_at: string;
  camera_error?: string;
  has_image?: boolean;
  mode?: string;
  status?: { control: { command: Record<string, unknown>; last_ack_at: string | null } };
  accepted_events?: unknown[];
  provenance?: unknown;
};
type Detail = Recording & { samples: Sample[]; method: string };
export function ReplayConsole({
  onMemory,
  onRegister,
}: {
  onMemory: (s: Snapshot) => void;
  onRegister?: (s: Snapshot) => void;
}) {
  const { data, error } = useRecordings();
  const [selected, setSelected] = useState("");
  const [detail, setDetail] = useState<Detail | null>(null);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [failure, setFailure] = useState("");
  const current = selected || data?.sessions[0]?.id;
  const status = data?.sessions.find((s) => s.id === current)?.status;
  useEffect(() => {
    if (!current) return;
    const abort = new AbortController();
    setIndex(0);
    setPlaying(false);
    setDetail(null);
    void api<Detail>(`/recordings/${current}`, { signal: abort.signal })
      .then(setDetail)
      .catch((e) => {
        if (!abort.signal.aborted) setFailure(String(e));
      });
    return () => abort.abort();
  }, [current, status]);
  useEffect(() => {
    if (!playing || !detail) return;
    const timer = setInterval(
      () =>
        setIndex((i) => {
          if (i >= detail.samples.length - 1) {
            setPlaying(false);
            return i;
          }
          return i + 1;
        }),
      Math.max(100, (data?.sample_period_s ?? 0.2) * 1000),
    );
    return () => clearInterval(timer);
  }, [playing, detail]);
  const sample = detail?.samples[index];
  return (
    <section class="replay-workspace">
      <aside class="replay-list">
        <h2>{t("Recorded sessions")}</h2>
        <small>
          {data
            ? `${(data.used_bytes / 1048576).toFixed(1)} / ${Math.round(data.max_bytes / 1048576)} MiB`
            : "—"}
        </small>
        {data?.sessions.map((s) => (
          <button aria-pressed={current === s.id} onClick={() => setSelected(s.id)}>
            <strong>{t(s.kind === "capture" ? "Capture" : "Session")}</strong>
            <span>{when(s.started_at)}</span>
            <small>
              {s.status} · {s.reason}
            </small>
          </button>
        ))}
        {!data?.sessions.length && (
          <p>{t("Capture an image or record a session from Drive or Observe.")}</p>
        )}
      </aside>
      <div class="replay-detail">
        {(error || failure) && (
          <p role="alert" class="banner">
            {error || failure}
          </p>
        )}
        {detail && (
          <>
            <div class="section-title">
              <h2>{t("Replay · no motion commands")}</h2>
              <span class="badge amber">{detail.status}</span>
            </div>
            <p class="muted">
              {t(
                "Sampled images and accepted commands. Gaps are preserved; this is not continuous video or measured robot motion.",
              )}
            </p>
            {sample?.frame_id ? (
              <img
                class="replay-image"
                src={`/api/recordings/${detail.id}/frames/${sample.ordinal}`}
                alt={t("Recorded source frame")}
              />
            ) : (
              <p>{sample?.camera_error ?? t("No image recorded.")}</p>
            )}
            {detail.samples.length > 1 && (
              <div class="replay-transport">
                <button class="button secondary" onClick={() => setPlaying(!playing)}>
                  {t(playing ? "Pause replay" : "Play replay")}
                </button>
                <input
                  aria-label={t("Replay sample")}
                  type="range"
                  min="0"
                  max={detail.samples.length - 1}
                  value={index}
                  onInput={(e) => {
                    setPlaying(false);
                    setIndex(Number(e.currentTarget.value));
                  }}
                />
                <output>
                  {index + 1} / {detail.samples.length}
                </output>
              </div>
            )}
            <p class="muted">
              {sample?.captured_at} · {sample?.frame_id} · {t("Dropped command events")}:{" "}
              {detail.dropped_events}
            </p>
            <div class="replay-actions">
              <a
                class="button secondary"
                href={`/api/recordings/${detail.id}/export`}
                download
                onClick={(event) => {
                  event.preventDefault();
                  void saveURL(
                    `/api/recordings/${detail.id}/export`,
                    `recording-${detail.id}.json`,
                  ).catch(showExportError);
                }}
              >
                {t("Export metadata")}
              </a>
              {detail.kind === "capture" && sample?.frame_id && (
                <button
                  class="button primary"
                  onClick={() =>
                    onMemory({
                      id: detail.id,
                      frame_id: sample.frame_id!,
                      captured_at: sample.captured_at!,
                    })
                  }
                >
                  {t("Use capture in memory")}
                </button>
              )}
              {detail.kind === "capture" && sample?.frame_id && onRegister && (
                <button
                  class="button secondary"
                  onClick={() =>
                    onRegister({
                      id: detail.id,
                      frame_id: sample.frame_id!,
                      captured_at: sample.captured_at!,
                    })
                  }
                >
                  {t("Register object from capture")}
                </button>
              )}
              <button
                class="button secondary"
                disabled={detail.status === "recording"}
                onClick={() => {
                  if (!confirm(t("Delete this recorded evidence permanently?"))) return;
                  void api(`/recordings/${detail.id}`, { method: "DELETE" })
                    .then(() => {
                      setSelected("");
                      setDetail(null);
                    })
                    .catch((e) => setFailure(String(e)));
                }}
              >
                {t("Delete recording")}
              </button>
            </div>
            <details open>
              <DisclosureSummary>{t("Commands and source evidence")}</DisclosureSummary>
              <pre class="evidence-json">
                {JSON.stringify(
                  {
                    command: sample?.status?.control.command,
                    acknowledged_at: sample?.status?.control.last_ack_at,
                    events: sample?.accepted_events,
                    provenance: sample?.provenance,
                  },
                  null,
                  2,
                )}
              </pre>
            </details>
          </>
        )}
      </div>
    </section>
  );
}
