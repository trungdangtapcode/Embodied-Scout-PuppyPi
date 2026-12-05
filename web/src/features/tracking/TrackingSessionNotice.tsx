import { ScanEye } from "lucide-preact";
import { t } from "../../shared/i18n";
import type { TrackingSession } from "./trackingTypes";

function frameGapText(gap: NonNullable<TrackingSession["frame_gap"]>) {
  if (gap.reason === "capture_order" || gap.observed_s === null)
    return t("Camera capture time did not advance.");
  const messages = {
    no_pending_source: "No next frame was available after {observed} ms. Limit {limit} ms.",
    bootstrap_gap:
      "The earliest retained frame was {observed} ms after the last model input. Limit {limit} ms.",
    source_gap: "The newest frame was {observed} ms after the last model input. Limit {limit} ms.",
  } as const;
  return t(messages[gap.reason], {
    observed: Math.round(gap.observed_s * 1000),
    limit: Math.round(gap.limit_s * 1000),
  });
}

function resultAgeText(age: NonNullable<TrackingSession["result_age"]>) {
  if (age.observed_s < 0) return t("The result's capture time was ahead of the host clock.");
  const message =
    age.stage === "after_commit"
      ? "The camera frame was {observed} ms old after saving the result. Limit {limit} ms."
      : "The camera frame was {observed} ms old before saving the result. Limit {limit} ms.";
  return t(message, {
    observed: Math.round(age.observed_s * 1000),
    limit: Math.round(age.limit_s * 1000),
  });
}

export function TrackingSessionNotice({
  session,
  workerReady,
  onNewTarget,
}: {
  session: TrackingSession;
  workerReady: boolean;
  onNewTarget?: () => void;
}) {
  if (!session.error_code && !onNewTarget) return null;
  return (
    <div class="tracking-session-notice">
      {session.error_code && (
        <div role="alert">
          <strong>
            <code>{session.error_code}</code>
          </strong>
          {session.frame_gap && <div>{frameGapText(session.frame_gap)}</div>}
          {session.result_age && <div>{resultAgeText(session.result_age)}</div>}
        </div>
      )}
      {onNewTarget && (
        <button class="button primary" disabled={!workerReady} onClick={onNewTarget}>
          <ScanEye size={17} />
          {t("New target")}
        </button>
      )}
    </div>
  );
}
