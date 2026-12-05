import { useCallback, useEffect, useRef, useState } from "preact/hooks";
import { api, ApiError } from "../shared/api";
import { t } from "../shared/i18n";

type Readback = () => Promise<void> | undefined;
type ActionState = { pending: boolean; error: string };
const idle: ActionState = { pending: false, error: "" };

/** Mutations belong to the signed-in view. Inventory belongs to the mounted panel. */
export function useAdminActions() {
  const [states, setStates] = useState(new Map<string, ActionState>());
  const requests = useRef(new Map<string, AbortController>());
  const readbacks = useRef(new Map<string, Readback>());

  useEffect(() => () => {
    const active = [...requests.current.values()];
    requests.current.clear();
    for (const request of active) request.abort();
  }, []);

  const registerReadback = useCallback((scope: string, readback: Readback) => {
    readbacks.current.set(scope, readback);
    return () => {
      if (readbacks.current.get(scope) === readback) readbacks.current.delete(scope);
    };
  }, []);

  function publish(key: string, state: ActionState) {
    setStates(previous => {
      const next = new Map(previous);
      if (state.pending || state.error) next.set(key, state);
      else next.delete(key);
      return next;
    });
  }

  async function run(scope: string, resource: string, path: string) {
    const key = `${scope}/${resource}`;
    if (requests.current.has(key)) return;
    const request = new AbortController();
    requests.current.set(key, request);
    const current = () => requests.current.get(key) === request;
    publish(key, { pending: true, error: "" });
    const deadline = setTimeout(() => request.abort(), 30_000);
    let message = "";
    try {
      await api(path, { method: "POST", signal: request.signal });
    } catch (error) {
      message = error instanceof ApiError
        ? error.message
        : t("Action acknowledgement could not be confirmed. Check the current status before retrying.");
    } finally {
      clearTimeout(deadline);
    }
    if (!current()) return;
    if (message) publish(key, { pending: true, error: message });
    try {
      // Only the currently mounted inventory for this scope can reconcile the response.
      await readbacks.current.get(scope)?.();
    } finally {
      if (current()) {
        requests.current.delete(key);
        publish(key, { pending: false, error: message });
      }
    }
  }

  return {
    state: (scope: string, resource: string) => states.get(`${scope}/${resource}`) ?? idle,
    registerReadback,
    run,
  };
}

export type AdminActions = ReturnType<typeof useAdminActions>;

export function useAdminReadback({ registerReadback }: AdminActions, scope: string, refresh: Readback) {
  const latest = useRef(refresh);
  latest.current = refresh;
  useEffect(() => registerReadback(scope, () => latest.current()), [scope, registerReadback]);
}
