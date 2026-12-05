import { Clock3, Download } from "lucide-preact";
import { evidence, when } from "../../shared/api";
import { saveJSON, showExportError } from "../../shared/download";
import { t } from "../../shared/i18n";
import type { RoomAnswer, RoomObservation } from "./roomTypes";

const reasonText = (reason: string) => {
  const messages: Record<string, string> = {
    historical_sighting: "A recorded sighting, not a claim about the current location.",
    recorded_witness: "A recorded observation supports presence within this time range.",
    recorded_counterexample:
      "A recorded observation contradicts continuous presence in this region.",
    unobserved_intervals: "Separate observations cannot establish what happened between captures.",
    capture_time_or_visibility_unknown:
      "Capture timing or visibility is insufficient for this time-range question.",
    conflicting_evidence: "The recorded observations conflict. Review the source images.",
    no_usable_evidence: "There is no usable recorded sighting for this question.",
    evidence_limit_reached: "Too much history to safely resolve this question in one assessment.",
  };
  return t(messages[reason] || reason);
};

function sightingSource(source: string) {
  if (source === "model_inference") return t("Automatic model sighting");
  if (source === "operator") return t("Operator assertion");
  return t("Recorded assertion");
}

export function roomQuestionLabel(kind: RoomAnswer["kind"]) {
  const labels = {
    last_seen: "Last seen",
    seen_during: "Seen during a time range",
    stayed_at: "Stayed throughout a time range",
  };
  return t(labels[kind]);
}

export function RoomAnswerEvidence({ answer, saved }: { answer: RoomAnswer; saved: boolean }) {
  const download = () =>
    void saveJSON(answer, `room-answer-${answer.id}.json`).catch(showExportError);

  return (
    <section
      class={`room-answer ${answer.status}`}
      aria-label={t("Room answer")}
      aria-live="polite"
    >
      <div class="section-title">
        <span class={`badge ${answer.status === "supported" ? "green" : "amber"}`}>
          {t(
            answer.status === "supported"
              ? "Supported"
              : answer.status === "refuted"
                ? "Contradicted"
                : "Unknown",
          )}
        </span>
        <button class="icon-button" onClick={download} aria-label={t("Download answer")}>
          <Download size={17} />
        </button>
      </div>
      <h3>
        {answer.object_name}
        {answer.station ? ` · ${answer.station}` : ""}
      </h3>
      <p class="muted">
        <span>{roomQuestionLabel(answer.kind)}</span>
        {saved && <> · {t("Saved answer")}</>}
      </p>
      <p>{reasonText(answer.reason)}</p>
      {answer.start_at && answer.end_at && (
        <small>
          {when(answer.start_at)} — {when(answer.end_at)}
        </small>
      )}
      {answer.evidence_truncated && (
        <p class="room-caveat">
          {t("The evidence window is limited. No complete-history claim is made.")}
        </p>
      )}
      <div class="answer-evidence">
        {answer.evidence.slice(0, 4).map((row) => (
          <a key={row.id} href={evidence(row.image_sha)} target="_blank" rel="noreferrer">
            <img
              src={evidence(row.image_sha)}
              alt={t("Evidence at {station}", { station: row.station })}
            />
            <span>
              <strong>{row.station}</strong>
              <small>{when(row.captured_at)}</small>
              <small>{sightingSource(row.source)}</small>
            </span>
          </a>
        ))}
      </div>
      <small class="muted">
        {t("Based on recorded evidence. Coverage between captures is unknown.")}
      </small>
    </section>
  );
}

export function RoomEvidenceTimeline({ timeline, truncated, filter, clearFilter }: {
  timeline: readonly RoomObservation[];
  truncated: boolean;
  filter: string;
  clearFilter: () => void;
}) {
  return (
    <section class="panel room-timeline">
      <div class="section-title">
        <h2>{t("Evidence timeline")}</h2>
        <Clock3 size={18} />
      </div>
      <div class="timeline-toolbar">
        <p class="muted">{t("Capture order, with uncertainty kept visible.")}</p>
        {filter && (
          <button class="text-button" onClick={clearFilter}>
            {t("Clear region filter")} · {filter}
          </button>
        )}
      </div>
      {!timeline.length && <p class="muted">{t("No observations in this view yet.")}</p>}
      {timeline.map((row, index) => (
        <div key={row.id} class="timeline-item">
          <a
            class="timeline-witness"
            href={evidence(row.image_sha)}
            target="_blank"
            rel="noreferrer"
          >
            <img
              src={evidence(row.image_sha)}
              alt={t("Evidence at {station}", { station: row.station })}
            />
          </a>
          <div class="timeline-copy">
            <time>{when(row.captured_at)}</time>
            <strong>{row.object_name}</strong>
            <span>
              {row.station} ·{" "}
              {t(
                row.effective_status === "present"
                  ? "Recorded present"
                  : row.effective_status === "absent"
                    ? "Recorded absent"
                    : "Unclear observation",
              )}
            </span>
            <small>
              {sightingSource(row.source)} · {row.mode}
            </small>
            {index < timeline.length - 1 &&
              row.captured_at !== timeline[index + 1].captured_at && (
                <div class="observation-gap">{t("Between captures: not verified")}</div>
              )}
          </div>
        </div>
      ))}
      {truncated && (
        <p class="muted">
          {t("Showing the most recent observations; earlier history remains stored.")}
        </p>
      )}
    </section>
  );
}
