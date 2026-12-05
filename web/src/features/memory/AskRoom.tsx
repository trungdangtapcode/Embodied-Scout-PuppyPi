import { useEffect, useRef, useState } from "preact/hooks";
import { Clock3, Search } from "lucide-preact";
import { api } from "../../shared/api";
import { t } from "../../shared/i18n";
import type { ObjectRecord } from "../../shared/types";
import { DisclosureSummary, Select } from "../../shared/UIControls";
import { RoomAnswerEvidence, roomQuestionLabel } from "./RoomEvidence";
import type { RoomAnswer } from "./roomTypes";

function localTime(date: Date) {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 19);
}

export function AskRoom({ objects, recent, station, onStation, onRecorded, disabled }: {
  objects: ObjectRecord[];
  recent: readonly RoomAnswer[];
  station: string;
  onStation: (station: string) => void;
  onRecorded: () => Promise<void>;
  disabled: boolean;
}) {
  const [objectId, setObjectId] = useState("");
  const [kind, setKind] = useState<RoomAnswer["kind"]>("last_seen");
  const [start, setStart] = useState(localTime(new Date(Date.now() - 3600000)));
  const [end, setEnd] = useState(localTime(new Date()));
  const [selection, setSelection] = useState<{ answer: RoomAnswer; draftKey: string | null } | null>(null);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const revision = useRef(0);
  const request = useRef<AbortController | null>(null);
  const selectedId = objects.some(object => object.id === objectId) ? objectId : objects[0]?.id || "";
  const draftKey = JSON.stringify(kind === "last_seen" ? [kind, selectedId] : [kind, selectedId, station, start, end]);
  const currentDraft = useRef(draftKey);
  currentDraft.current = draftKey;

  useEffect(() => () => {
    const active = request.current;
    request.current = null;
    active?.abort();
  }, []);

  function clearAnswer() {
    revision.current++;
    setSelection(null);
    setError("");
  }

  async function ask(event: Event) {
    event.preventDefault();
    if (disabled || !selectedId || request.current) return;
    clearAnswer();
    const questionRevision = revision.current;
    const active = new AbortController();
    request.current = active;
    setPending(true);
    const deadline = setTimeout(() => active.abort(), 5000);
    try {
      const answer = await api<RoomAnswer>("/room/queries", {
        method: "POST",
        signal: active.signal,
        body: JSON.stringify({
          kind,
          object_id: selectedId,
          ...(kind === "last_seen" ? {} : {
            station, start_at: new Date(start).toISOString(), end_at: new Date(end).toISOString(),
          }),
        }),
      });
      if (request.current !== active) return;
      if (revision.current === questionRevision && currentDraft.current === draftKey)
        setSelection({ answer, draftKey });
      // An executed question remains in history even if the operator moved on.
      await onRecorded();
    } catch (error) {
      if (request.current === active && revision.current === questionRevision && currentDraft.current === draftKey)
        setError(error instanceof Error ? error.message : String(error));
    } finally {
      clearTimeout(deadline);
      if (request.current === active) {
        request.current = null;
        setPending(false);
      }
    }
  }

  return (
    <section class="panel ask-room">
      <div class="section-title">
        <h2>{t("Ask Room")}</h2>
        <Search size={18} />
      </div>
      <p class="muted">{t("A precise question, with source images in the answer.")}</p>
      <form onSubmit={ask}>
        <label>
          {t("Question")}
          <Select aria-label={t("Question")} value={kind} onChange={event => {
            clearAnswer();
            setKind(event.currentTarget.value as RoomAnswer["kind"]);
          }}>
            <option value="last_seen">{t("Where was it last seen?")}</option>
            <option value="seen_during">{t("Was it seen here during this time?")}</option>
            <option value="stayed_at">{t("Did it stay here throughout this time?")}</option>
          </Select>
        </label>
        <label>
          {t("Object")}
          <Select aria-label={t("Object")} required value={selectedId} onChange={event => {
            clearAnswer();
            setObjectId(event.currentTarget.value);
          }}>
            <option value="" disabled>{t("Choose a taught object")}</option>
            {objects.map(object => <option key={object.id} value={object.id}>{object.name}</option>)}
          </Select>
        </label>
        {kind !== "last_seen" && (
          <>
            <label>
              {t("Region")}
              <input required maxLength={120} value={station} list="room-regions" onInput={event => {
                clearAnswer();
                onStation(event.currentTarget.value);
              }} />
            </label>
            <div class="time-range">
              <label>
                {t("From")}
                <input required type="datetime-local" step="1" value={start} onInput={event => {
                  clearAnswer();
                  setStart(event.currentTarget.value);
                }} />
              </label>
              <label>
                {t("Until")}
                <input required type="datetime-local" step="1" value={end} onInput={event => {
                  clearAnswer();
                  setEnd(event.currentTarget.value);
                }} />
              </label>
            </div>
            <button type="button" class="text-button" onClick={() => {
              clearAnswer();
              setStart(localTime(new Date(Date.now() - 3600000)));
              setEnd(localTime(new Date()));
            }}>{t("Use latest hour")}</button>
          </>
        )}
        <button class="button primary wide" disabled={disabled || pending || !selectedId}>
          <Search size={16} />
          {t(pending ? "Working…" : "Ask from evidence")}
        </button>
      </form>
      {error && <p role="alert" class="notice-inline">{error}</p>}
      {selection && (selection.draftKey === null || selection.draftKey === draftKey) &&
        <RoomAnswerEvidence answer={selection.answer} saved={selection.draftKey === null} />}
      {!!recent.length && (
        <details class="recent-answers">
          <DisclosureSummary>{t("Saved answers")}</DisclosureSummary>
          {recent.map(query => (
            <button type="button" key={query.id} onClick={() => {
              clearAnswer();
              setSelection({ answer: query, draftKey: null });
            }}>
              <span>{query.object_name}<small>{roomQuestionLabel(query.kind)}</small></span>
              <Clock3 size={15} />
            </button>
          ))}
        </details>
      )}
    </section>
  );
}
