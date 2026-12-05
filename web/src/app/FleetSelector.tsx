import { useCallback, useEffect, useRef, useState } from "preact/hooks";
import { api, ApiError, post, robotId } from "../shared/api";
import { t } from "../shared/i18n";
import { Select } from "../shared/UIControls";
import { usePolledSnapshot } from "../shared/usePolledSnapshot";
import { OperatorSessionCheck, useOperatorSession } from "./useOperatorSession";
import "./fleet.css";

type Target = { id: string; name: string; mode: string; connected: boolean; fresh: boolean };
type Fleet = { robots: Target[]; selected: string | null; generation: number; blocked: boolean; pending: boolean };
const selectionDeadlineMs = 5000;

function openRobot(id: string) {
  const destination = "/robots/" + encodeURIComponent(id);
  if (destination === location.pathname) location.reload();
  else location.assign(destination);
}

export function FleetSelector({ onSwitch, onExpired }: { onSwitch?: () => void; onExpired: () => void }) {
  const { snapshot: fleet, error: inventoryError, errorStatus, refreshing, refresh } =
    usePolledSnapshot<Fleet>("/robots", {
      intervalMs: 2000,
      timeoutMs: 4000,
      timeoutMessage: t("Robot list timed out."),
    });
  const inventoryUnavailable = !!inventoryError || refreshing;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [unconfirmedGeneration, setUnconfirmedGeneration] = useState<number | null>(null);
  const selectionRequest = useRef<AbortController | null>(null);
  const showFailure = useCallback((failure: unknown) => {
    if (failure instanceof ApiError && failure.status === 401) onExpired();
    else setError(String(failure));
  }, [onExpired]);
  useEffect(() => {
    if (errorStatus === 401) onExpired();
  }, [errorStatus, onExpired]);

  useEffect(() => () => {
    const request = selectionRequest.current;
    selectionRequest.current = null;
    request?.abort();
  }, []);

  async function select(id: string) {
    if (!id || selectionRequest.current || !fleet || fleet.pending || inventoryUnavailable) return;
    const generation = fleet.generation;
    const request = new AbortController();
    selectionRequest.current = request;
    const deadline = setTimeout(() => request.abort(), selectionDeadlineMs);
    setBusy(true);
    setError("");
    setUnconfirmedGeneration(null);
    onSwitch?.();
    try {
      const result = await api<{ selected: string }>("/selection", {
        method: "POST", signal: request.signal, body: JSON.stringify({ robot_id: id, generation }),
      });
      if (selectionRequest.current === request) openRobot(result.selected);
    } catch (failure) {
      if (selectionRequest.current !== request) return;
      if (failure instanceof ApiError && failure.status < 500 && failure.status !== 408) {
        showFailure(failure);
      } else {
        setUnconfirmedGeneration(generation);
      }
      selectionRequest.current = null;
      setBusy(false);
    } finally {
      clearTimeout(deadline);
    }
  }

  const current = fleet?.robots.find(target => target.id === robotId);
  const anotherTab = !inventoryUnavailable && current && fleet?.selected !== current.id;
  const pending = busy || (!inventoryUnavailable && fleet?.pending);
  const blocked = !inventoryUnavailable && fleet?.blocked;
  const loading = !fleet && !inventoryError;
  const unconfirmed = unconfirmedGeneration !== null;
  // Navigation uses a later authoritative inventory, with no new selection POST.
  const selectedAfterFailure = !inventoryUnavailable && unconfirmed && fleet &&
    fleet.generation > unconfirmedGeneration && fleet.selected !== robotId
    ? fleet.robots.find(target => target.id === fleet.selected)
    : undefined;
  return (
    <section class="fleet-selection" aria-label={t("Fleet selection")}>
      <div class="fleet-target">
        <Select aria-label={t("Select robot")} disabled={!fleet || busy || fleet.pending || inventoryUnavailable}
          value={robotId ?? ""} onChange={event => void select(event.currentTarget.value)}>
          <option value="" disabled>{t("Select robot")}</option>
          {fleet?.robots.map(target => (
            <option key={target.id} value={target.id}>
              {target.name} · {t(target.fresh ? "Live" : target.connected ? "Waiting for fresh camera" : "Offline")}
            </option>
          ))}
        </Select>
        {current && <span class="fleet-mode">{t(current.mode === "simulation" ? "Simulation" : "Physical")}</span>}
      </div>
      {(loading || inventoryError || pending || blocked || anotherTab || error || unconfirmed) && (
        <div class="fleet-feedback">
          {loading && <small role="status">{t("Loading robot list…")}</small>}
          {inventoryError && (
            <>
              <small role="alert">{inventoryError}</small>
              <button class="button secondary fleet-retry" disabled={refreshing}
                onClick={() => void refresh()}>{t(refreshing ? "Checking robot list…" : "Retry robot list")}</button>
            </>
          )}
          {pending && <small role="status">{t("Switching robot. Checking stop…")}</small>}
          {blocked && <small role="alert">{t("Previous robot stop is unconfirmed. Drive is locked.")}</small>}
          {unconfirmed && <small role="alert">{t("Robot switch response unavailable. Check the current selection.")}</small>}
          {anotherTab && !blocked && !unconfirmed && <small role="status">{t("Another tab selected a different robot.")}</small>}
          {selectedAfterFailure && (
            <button class="button secondary fleet-retry" disabled={pending}
              onClick={() => openRobot(selectedAfterFailure.id)}>{t("Open {robot}", { robot: selectedAfterFailure.name })}</button>
          )}
          {!selectedAfterFailure && current && (blocked || anotherTab) && (
            <button class="button secondary fleet-retry" disabled={pending}
              onClick={() => void select(current.id)}>{t(blocked ? "Retry stop check" : "Select this robot")}</button>
          )}
          {error && <small role="alert">{error}</small>}
        </div>
      )}
    </section>
  );
}

export function FleetLanding() {
  const { status, setStatus, retry } = useOperatorSession();
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const expireSession = useCallback(() => {
    setStatus("unpaired");
    setError(t("This device is no longer paired. Enter the host pairing code again."));
  }, [setStatus]);
  return (
    <main class="pair-screen fleet-landing">
      <section class="pair-form">
        <img src="/icon.svg" alt="" width="48" height="48" />
        <h1>Scout Fleet</h1>
        {(status === "checking" || status === "unavailable") &&
          <OperatorSessionCheck checking={status === "checking"} onRetry={retry} />}
        {status === "paired" && <FleetSelector onExpired={expireSession} />}
        {status === "unpaired" && (
          <form onSubmit={async (event) => {
            event.preventDefault();
            if (busy) return;
            setBusy(true);
            setError("");
            try {
              await post("/session", { token });
              setStatus("paired");
              setToken("");
            } catch (error) {
              setError(String(error));
            } finally {
              setBusy(false);
            }
          }}>
            <label>{t("Pairing code")}
              <input type="password" autoComplete="off" required value={token}
                onInput={event => setToken(event.currentTarget.value)} />
            </label>
            <button class="button primary wide" disabled={busy}>{t("Open Field Console")}</button>
          </form>
        )}
        {error && <p role="alert" class="notice-inline">{error}</p>}
      </section>
    </main>
  );
}
