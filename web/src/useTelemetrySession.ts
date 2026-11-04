import { useEffect, useRef, useState } from "preact/hooks";
export type Payload = Record<string, any>;
export type RecordRow = {
  ordinal: number;
  received_ns: number;
  kind: string;
  payload: Payload;
  frame_id: string | null;
  sha256: string | null;
};
export type Session = {
  id: string;
  started_ns: number;
  status: string;
  origin: string;
  dropped: number;
  reason: string | null;
  bytes: number;
  manifest: Payload;
};
export type Overview = {
  active_id: string | null;
  sessions: Session[];
  resources: Payload | null;
  workers: Payload[];
  error: string | null;
  queue_depth: number;
  queue_capacity: number;
  dropped: number;
  max_bytes: number;
};
export type Page = {
  records: RecordRow[];
  next_after: number;
  has_more: boolean;
  skipped_in_live_view?: number;
};

async function read<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(`/api/telemetry${path}`, { signal, cache: "no-store" });
  const data = await response.json();
  if (!response.ok)
    throw new Error(data.error?.message || data.detail || `HTTP ${response.status}`);
  return data;
}

/** Bounded polling and cancellation, separate from chart/presentation lifecycles. */
export function useTelemetrySession() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [session, setSession] = useState("");
  const [records, setRecords] = useState<RecordRow[]>([]);
  const [error, setError] = useState("");
  const [paused, setPaused] = useState(false);
  const [more, setMore] = useState(false);
  const [pageAfter, setPageAfter] = useState(-1);
  const [revision, setRevision] = useState(0);
  const [pageSize, setPageSize] = useState(500);
  const [skipped, setSkipped] = useState(0);
  const rows = useRef<RecordRow[]>([]);
  useEffect(() => {
    if (paused) return;
    let closed = false,
      busy = false;
    let controller: AbortController | null = null;
    rows.current = [];
    setRecords([]);
    setSkipped(0);
    let after = pageAfter;
    const load = async () => {
      if (closed || busy || document.hidden || paused) return;
      busy = true;
      controller = new AbortController();
      const deadline = setTimeout(() => controller?.abort(), 2000);
      try {
        const value = await read<Overview>("", controller.signal);
        if (closed) return;
        setOverview(value);
        const ident = session || value.active_id || value.sessions[0]?.id;
        if (!session && ident) {
          setSession(ident);
          return;
        }
        if (ident) {
          const isLive =
            value.active_id === ident &&
            value.sessions.find((s) => s.id === ident)?.status === "recording";
          if (isLive || !rows.current.length) {
            const page = await read<Page>(
              `/sessions/${encodeURIComponent(ident)}/records?after=${after}&limit=${pageSize}&tail=${isLive}`,
              controller.signal,
            );
            if (closed) return;
            rows.current = (isLive ? [...rows.current, ...page.records] : page.records).slice(
              -pageSize,
            );
            after = page.next_after;
            setMore(page.has_more);
            setSkipped((v) => v + (page.skipped_in_live_view || 0));
            setRecords(rows.current);
          }
        }
        setError(value.error || "");
      } catch (e) {
        if (!closed) setError(String(e));
      } finally {
        clearTimeout(deadline);
        busy = false;
      }
    };
    void load();
    const interval = setInterval(() => void load(), 250);
    return () => {
      closed = true;
      clearInterval(interval);
      controller?.abort();
    };
  }, [session, paused, pageAfter, revision, pageSize]);
  return {
    overview,
    session,
    setSession,
    records,
    error,
    setError,
    paused,
    setPaused,
    more,
    setPageAfter,
    setRevision,
    pageSize,
    setPageSize,
    skipped,
  };
}
