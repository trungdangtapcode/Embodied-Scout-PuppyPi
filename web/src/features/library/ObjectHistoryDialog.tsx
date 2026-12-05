import { useEffect, useRef, useState } from "preact/hooks";
import { Camera, History as HistoryIcon } from "lucide-preact";
import { api, evidence, when } from "../../shared/api";
import { t } from "../../shared/i18n";
import { Modal } from "../../shared/Modal";
import { statusLabel } from "../../shared/statusLabel";
import type { History, ObjectRecord } from "../../shared/types";
import { DisclosureSummary, Empty } from "../../shared/UIControls";
import type { AppendTarget } from "../registration/registrationApi";

export function ObjectHistoryDialog({ object, onClose, onChanged, onAddViews }: {
  object: ObjectRecord;
  onClose: () => void;
  onChanged: () => Promise<void>;
  onAddViews: (target: AppendTarget) => void;
}) {
  const [shown, setShown] = useState(object);
  const [name, setName] = useState(object.name);
  const [history, setHistory] = useState<History | null>(null);
  const [historyError, setHistoryError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [mutationError, setMutationError] = useState("");
  const [busy, setBusy] = useState(false);
  const mounted = useRef(false);
  const saving = useRef(false);
  const path = `/objects/${object.id}`;

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  useEffect(() => {
    const request = new AbortController();
    let active = true;
    const deadline = setTimeout(() => request.abort(), 5000);
    void api<History>(`${path}/history`, { signal: request.signal })
      .then(value => { if (active) setHistory(value); })
      .catch(() => { if (active) setHistoryError(true); })
      .finally(() => clearTimeout(deadline));
    return () => {
      active = false;
      clearTimeout(deadline);
      request.abort();
    };
  }, [path, attempt]);

  async function save(method: "PATCH" | "DELETE") {
    if (saving.current) return;
    saving.current = true;
    setBusy(true);
    setMutationError("");
    const request = new AbortController();
    const deadline = setTimeout(() => request.abort(), 12000);
    try {
      const updated = await api<ObjectRecord>(path, {
        method,
        body: method === "PATCH" ? JSON.stringify({ name }) : undefined,
        signal: request.signal,
      });
      if (mounted.current) {
        if (method === "DELETE") onClose();
        else {
          setShown(updated);
          setName(updated.name);
        }
      }
    } catch (error) {
      if (mounted.current) setMutationError(error instanceof Error ? error.message : String(error));
    } finally {
      clearTimeout(deadline);
      // Reconcile saved changes even when the dialog closed or the response was lost.
      try {
        await onChanged();
      } finally {
        saving.current = false;
        if (mounted.current) setBusy(false);
      }
    }
  }

  return (
    <Modal title={shown.name} onClose={onClose}>
      <div class="history-refs">
        {shown.references.map((ref, index) => (
          <img key={index} src={evidence(ref.image_sha)} alt={t("Reference image")} />
        ))}
      </div>
      <button class="button secondary" disabled={busy} onClick={() => onAddViews({
        id: shown.id,
        name: shown.name,
        gallery_revision: shown.gallery_revision,
      })}>
        <Camera size={18} />
        {t("Add camera views")}
      </button>
      <details>
        <DisclosureSummary>{t("Reference methods and provenance")}</DisclosureSummary>
        <p>{t("Names and view grouping are supplied by the operator. Registration does not qualify recognition accuracy.")}</p>
        {shown.references.map((ref, index) => (
          <pre key={index} class="registration-lineage">
            {JSON.stringify(ref.lineage ?? { source: "legacy_source_unknown" }, null, 2)}
          </pre>
        ))}
      </details>
      <form class="rename-row" onSubmit={event => { event.preventDefault(); void save("PATCH"); }}>
        <label>
          {t("Object name")}
          <input name="name" value={name} onInput={event => setName(event.currentTarget.value)}
            maxLength={120} disabled={busy} required />
        </label>
        <button class="button secondary" disabled={busy}>{t("Rename")}</button>
      </form>
      {mutationError && <p class="notice-inline" role="alert">{mutationError}</p>}
      <h3><HistoryIcon size={18} />{t("Observation history")}</h3>
      <p class="hint">{t("A past sighting does not establish the current location.")}</p>
      {!!history?.automatic_sightings?.length && (
        <section aria-label="Automatic model sightings">
          <h3>Automatic model sightings</h3>
          {history.automatic_sightings.map(sighting => (
            <article class="search-sighting" key={sighting.search_id}>
              <strong>{sighting.station} · {when(sighting.captured_at)}</strong>
              <small>Learned inference + custom multi-view geometry · {sighting.mode}</small>
              <div>
                {sighting.evidence_views.map(view => (
                  <a key={view.ordinal} href={evidence(view.frame.image_sha)} target="_blank" rel="noreferrer">
                    <img src={evidence(view.frame.image_sha)} alt={`Automatic model sighting view ${view.ordinal + 1}`} />
                  </a>
                ))}
              </div>
            </article>
          ))}
        </section>
      )}
      {historyError ? (
        <div>
          <p class="notice-inline" role="alert">{t("Could not load observation history.")}</p>
          <button type="button" class="button secondary" onClick={() => {
            setHistoryError(false);
            setAttempt(value => value + 1);
          }}>{t("Retry")}</button>
        </div>
      ) : !history ? (
        <p role="status">{t("Loading evidence…")}</p>
      ) : history.observations.length ? (
        history.observations.map(obs => (
          <div class="observation-row" key={obs.id}>
            <a href={evidence(obs.image_sha)} target="_blank" rel="noreferrer">
              <img src={evidence(obs.image_sha)} alt={t("Evidence: {name}", { name: statusLabel(obs.assertion) })} />
            </a>
            <div>
              <strong>{statusLabel(obs.assertion)} · {obs.station}</strong>
              <small>{when(obs.captured_at)} · {obs.mode} · {obs.source}</small>
              <small>{String(obs.provenance.capture_time_basis || obs.provenance.source || "No capture metadata")}</small>
            </div>
          </div>
        ))
      ) : history.automatic_sightings?.length ? null : (
        <Empty title={t("No observations yet")}>
          {t("Record camera evidence in Inspect to build a history.")}
        </Empty>
      )}
      <button class="button danger-outline wide" disabled={busy} onClick={() => {
        if (confirm(t("Archive {name}? Existing evidence will be preserved.", { name: shown.name })))
          void save("DELETE");
      }}>{t("Archive object")}</button>
    </Modal>
  );
}
