import { useEffect, useState } from "preact/hooks";
import { api, apiPath } from "../../shared/api";
import { saveURL, showExportError } from "../../shared/download";
import { t } from "../../shared/i18n";
import { DisclosureSummary } from "../../shared/UIControls";
import { recordingReadDeadlineMs, type Recording, type Snapshot } from "./recordings";
import { useRecordedImage } from "./useRecordedImage";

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

export type ReplayActions = {
  onMemory: (capture: Snapshot) => void;
  onRegister?: (capture: Snapshot) => void;
};

export function ReplaySession({
  recording,
  statusText,
  samplePeriod,
  onMemory,
  onRegister,
}: ReplayActions & { recording: Recording; statusText: string; samplePeriod: number }) {
  const { id, status } = recording;
  const [detail, setDetail] = useState<Detail | null>(null);
  const [loadError, setLoadError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [failure, setFailure] = useState("");
  const [deletion, setDeletion] = useState<"idle" | "pending" | "deleted">("idle");
  const sample = detail?.samples[index];
  const gapMessage = sample?.camera_error === "CAMERA_DISCONNECTED"
    ? t("Camera disconnected at this sample.")
    : sample?.camera_error ?? t("No image recorded.");
  const imageSource = deletion === "idle" && sample?.frame_id
    ? apiPath(`/recordings/${id}/frames/${sample.ordinal}`)
    : null;
  const image = useRecordedImage(imageSource);

  useEffect(() => {
    const request = new AbortController();
    let active = true;
    const deadline = setTimeout(() => request.abort(), recordingReadDeadlineMs);
    setIndex(0);
    setPlaying(false);
    setDetail(null);
    setLoadError("");
    void api<Detail>(`/recordings/${id}`, { signal: request.signal })
      .then((loaded) => {
        if (active) setDetail(loaded);
      })
      .catch((error) => {
        if (active) {
          setLoadError(request.signal.aborted ? "Recording details timed out." : String(error));
        }
      })
      .finally(() => clearTimeout(deadline));
    return () => {
      active = false;
      clearTimeout(deadline);
      request.abort();
    };
  }, [id, status, attempt]);

  useEffect(() => {
    if (!playing || !detail) return;
    if (image.error || index >= detail.samples.length - 1) {
      setPlaying(false);
      return;
    }
    if (image.loading) return;
    const timer = setTimeout(() => setIndex(index + 1), Math.max(100, samplePeriod * 1000));
    return () => clearTimeout(timer);
  }, [playing, detail, index, image.loading, image.error, samplePeriod]);

  async function remove() {
    if (!confirm(t("Delete this recorded evidence permanently?"))) return;
    setDeletion("pending");
    setPlaying(false);
    setFailure("");
    try {
      await api(`/recordings/${id}`, { method: "DELETE" });
      setDeletion("deleted");
    } catch (error) {
      setFailure(String(error));
      setDeletion("idle");
    }
  }

  if (deletion === "pending") return <p role="status">{t("Deleting recording…")}</p>;
  if (deletion === "deleted") return <p role="status">{t("Recording deleted.")}</p>;
  return (
    <>
      {failure && (
        <p role="alert" class="banner">
          {t(failure)}
        </p>
      )}
      {loadError && (
        <div>
          <p role="alert" class="banner">{t(loadError)}</p>
          <button class="button secondary" onClick={() => setAttempt(value => value + 1)}>
            {t("Retry recording")}
          </button>
        </div>
      )}
      {!detail && !loadError && <p role="status">{t("Loading recording…")}</p>}
      {detail && (
        <>
          <div class="section-title">
            <h2>{t("Replay · no motion commands")}</h2>
            <span class="badge amber">{statusText}</span>
          </div>
          <p class="muted">
            {t(
              "Sampled images and accepted commands. Gaps are preserved; this is not continuous video or measured robot motion.",
            )}
          </p>
          <div class="replay-viewport">
            {image.url && (
              <img class="replay-image" src={image.url} data-source-url={imageSource}
                alt={t("Recorded source frame")} />
            )}
            {image.loading && <p role="status">{t("Loading recorded image…")}</p>}
            {image.error && (
              <div>
                <p role="status">{t(image.error)}</p>
                <button class="button secondary" onClick={image.retry}>{t("Retry image")}</button>
              </div>
            )}
            {!imageSource && <p role="status">{gapMessage}</p>}
          </div>
          {detail.samples.length > 1 && (
            <div class="replay-transport">
              <button class="button secondary" disabled={!!image.error && !playing} onClick={() => setPlaying(!playing)}>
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
            {sample && <>{sample.captured_at ?? sample.sampled_at} · </>}
            {sample?.frame_id && <>{sample.frame_id} · </>}
            {t("Dropped command events")}:{" "}
            {detail.dropped_events}
          </p>
          <div class="replay-actions">
            <a
              class="button secondary"
              href={apiPath(`/recordings/${detail.id}/export`)}
              download
              onClick={(event) => {
                event.preventDefault();
                void saveURL(
                  apiPath(`/recordings/${detail.id}/export`),
                  `recording-${detail.id}.json`,
                ).catch(showExportError);
              }}
            >
              {t("Export metadata")}
            </a>
            {detail.kind === "capture" && sample?.frame_id && (
              <button
                class="button primary"
                disabled={!image.url}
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
                disabled={!image.url}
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
              onClick={() => void remove()}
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
    </>
  );
}
