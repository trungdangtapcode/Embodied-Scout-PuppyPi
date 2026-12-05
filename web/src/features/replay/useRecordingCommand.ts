import { useCallback, useEffect, useRef, useState } from "preact/hooks";
import { api } from "../../shared/api";
import { t } from "../../shared/i18n";

type Readback = () => Promise<void> | undefined;
const commandDeadlineMs = 5000;

/** One explicit recording command across the mounted robot console. */
export function useRecordingCommand(onError: (message: string) => void) {
  const [pending, setPending] = useState<"start" | "stop" | null>(null);
  const active = useRef<AbortController | null>(null);
  const readbacks = useRef(new Set<Readback>());

  useEffect(() => () => {
    const request = active.current;
    active.current = null;
    request?.abort();
  }, []);

  const registerReadback = useCallback((readback: Readback) => {
    readbacks.current.add(readback);
    return () => { readbacks.current.delete(readback); };
  }, []);

  async function toggle(recordingId: string | null) {
    if (active.current) return;
    const request = new AbortController();
    active.current = request;
    setPending(recordingId ? "stop" : "start");
    const deadline = setTimeout(() => request.abort(), commandDeadlineMs);
    try {
      const path = recordingId ? `/recordings/${recordingId}/stop` : "/recordings";
      await api(path, { method: "POST", signal: request.signal });
    } catch (error) {
      if (active.current === request) {
        onError(request.signal.aborted
          ? t("Recording confirmation timed out. Check the current recording status.")
          : error instanceof Error ? t(error.message) : String(error));
      }
    } finally {
      clearTimeout(deadline);
    }
    if (active.current !== request) return;
    try {
      await Promise.all([...readbacks.current].map(read => read()));
    } finally {
      if (active.current === request) {
        active.current = null;
        setPending(null);
      }
    }
  }

  return { pending, registerReadback, toggle };
}

export type RecordingCommand = ReturnType<typeof useRecordingCommand>;
