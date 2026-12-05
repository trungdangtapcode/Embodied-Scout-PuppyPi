import { useLayoutEffect, useState } from "preact/hooks";
import { when } from "../../shared/api";
import { t } from "../../shared/i18n";
import { useRecordings, type Recording } from "./recordings";
import { ReplaySession, type ReplayActions } from "./ReplaySession";
import type { RecordingCommand } from "./useRecordingCommand";

export function ReplayConsole({ recording, ...actions }: ReplayActions & { recording: RecordingCommand }) {
  const { data, error } = useRecordings(recording);
  const [selected, setSelected] = useState("");
  const sessions = data?.sessions ?? [];
  const current = sessions.find((session) => session.id === selected) ?? sessions[0];
  const currentId = current?.id ?? "";
  useLayoutEffect(() => {
    // Keep the displayed selection when another session adds a newer recording.
    setSelected(currentId);
  }, [currentId]);
  const statusText = (session: Recording) =>
    data?.finalizing && session.id === data.active_id ? t("Finalizing recording") : session.status;
  return (
    <section class="replay-workspace">
      <aside class="replay-list">
        <h2>{t("Recorded sessions")}</h2>
        <small>
          {data
            ? `${(data.used_bytes / 1048576).toFixed(1)} / ${Math.round(data.max_bytes / 1048576)} MiB`
            : "—"}
        </small>
        {sessions.map((session) => (
          <button
            key={session.id}
            aria-pressed={current?.id === session.id}
            onClick={() => setSelected(session.id)}
          >
            <strong>{t(session.kind === "capture" ? "Capture" : "Session")}</strong>
            <span>{when(session.started_at)}</span>
            <small>
              {statusText(session)} · {session.reason}
            </small>
          </button>
        ))}
        {!data && !error && <p role="status">{t("Loading recordings…")}</p>}
        {data && !sessions.length && (
          <p>{t("Capture an image or record a session from Drive or Observe.")}</p>
        )}
      </aside>
      <div class="replay-detail">
        {(error || data?.error) && (
          <p role="alert" class="banner">
            {t(error || data?.error || "")}
          </p>
        )}
        {current && (
          <ReplaySession
            key={current.id}
            recording={current}
            statusText={statusText(current)}
            samplePeriod={data?.sample_period_s ?? 0.2}
            {...actions}
          />
        )}
      </div>
    </section>
  );
}
