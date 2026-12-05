import { useEffect, useRef, useState } from "preact/hooks";
import { api, ApiError } from "./api";

type PollOptions = {
  intervalMs: number;
  timeoutMs: number;
  pauseWhenHidden?: boolean;
  pollEnabled?: boolean;
  timeoutMessage?: string;
};

/** One snapshot request at a time. Explicit refresh supersedes the previous read. */
export function usePolledSnapshot<T>(path: string, {
  intervalMs, timeoutMs, pauseWhenHidden, pollEnabled = true, timeoutMessage,
}: PollOptions) {
  const [snapshot, setSnapshot] = useState<T | null>(null);
  const [failure, setFailure] = useState<{ message: string; status?: number } | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const refresh = useRef<(() => Promise<void>) | null>(null);

  useEffect(() => {
    let activeRead: AbortController | null = null;
    let timer: ReturnType<typeof setTimeout>;
    let closed = false;

    const schedule = () => {
      if (pollEnabled) timer = setTimeout(poll, intervalMs);
    };

    async function poll(force = false) {
      if (!force && pauseWhenHidden && document.hidden) {
        schedule();
        return;
      }
      const request = new AbortController();
      activeRead = request;
      const deadline = setTimeout(() => request.abort(), timeoutMs);
      const current = () => !closed && activeRead === request;
      try {
        const result = await api<T>(path, { signal: request.signal, cache: "no-store" });
        if (request.signal.aborted) throw request.signal.reason;
        if (current()) {
          setSnapshot(result);
          setFailure(null);
        }
      } catch (error) {
        if (current()) {
          setFailure({
            message: request.signal.aborted && timeoutMessage ? timeoutMessage : String(error),
            status: !request.signal.aborted && error instanceof ApiError ? error.status : undefined,
          });
        }
      } finally {
        clearTimeout(deadline);
        if (current()) {
          activeRead = null;
          setRefreshing(false);
          schedule();
        }
      }
    }

    refresh.current = () => {
      clearTimeout(timer);
      activeRead?.abort();
      setRefreshing(true);
      return poll(true);
    };
    void poll();
    return () => {
      closed = true;
      clearTimeout(timer);
      activeRead?.abort();
      refresh.current = null;
    };
  }, [path, intervalMs, timeoutMs, pauseWhenHidden, pollEnabled, timeoutMessage]);

  return {
    snapshot,
    error: failure?.message ?? "",
    errorStatus: failure?.status,
    refreshing,
    refresh: () => refresh.current?.(),
  };
}
