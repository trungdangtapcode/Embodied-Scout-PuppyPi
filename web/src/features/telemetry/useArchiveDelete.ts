import { useEffect, useRef, useState } from "preact/hooks";
import { api } from "../../shared/api";
import { t } from "../../shared/i18n";
import type { Session } from "./useTelemetrySession";

export function useArchiveDelete({
  onDeleted,
  refreshOverview,
}: {
  onDeleted: (id: string) => void;
  refreshOverview: () => void;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const active = useRef<AbortController | null>(null);

  const abort = () => {
    const request = active.current;
    active.current = null;
    request?.abort();
  };
  useEffect(() => abort, []);

  const cancel = () => {
    abort();
    setPending(false);
    setError("");
  };

  const remove = async (id: string) => {
    if (active.current) return;
    const request = new AbortController();
    active.current = request;
    setPending(true);
    setError("");
    const path = `/telemetry/sessions/${encodeURIComponent(id)}`;
    let deadline = setTimeout(() => request.abort(), 2000);
    try {
      const session = await api<Session>(path, { signal: request.signal, cache: "no-store" });
      clearTimeout(deadline);
      if (active.current !== request) return;
      if (session.retained || session.status === "recording") {
        setError(session.retained ? "The retained archive is read-only." : "The active host session cannot be deleted.");
        refreshOverview();
        return;
      }
      if (!confirm(t("Delete this telemetry session and its retained images?"))) return;
      deadline = setTimeout(() => request.abort(), 5000);
      await api(path, { method: "DELETE", signal: request.signal });
      if (active.current === request) {
        onDeleted(id);
        refreshOverview();
      }
    } catch (failure) {
      if (active.current === request) {
        setError(request.signal.aborted
          ? "Archive action timed out. Check the session before retrying."
          : failure instanceof Error ? failure.message : String(failure));
        refreshOverview();
      }
    } finally {
      clearTimeout(deadline);
      if (active.current === request) {
        active.current = null;
        setPending(false);
      }
    }
  };

  return { pending, error, remove, cancel };
}
