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

export const LIVE_SESSION = "@live";
export type LivePage = Page & {
  stream_id: string;
  started_ns: number;
  server_ns: number;
  current: Payload | null;
  resources: Payload | null;
  workers: Payload[];
  recording: boolean;
  error: string | null;
  live_dropped: number;
  ring_replaced: number;
};

/** Independent bounded Live and archive requests; no history catch-up for Live. */
export function useTelemetrySession() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [session, setSession] = useState(LIVE_SESSION);
  const [records, setRecords] = useState<RecordRow[]>([]);
  const [error, setError] = useState("");
  const [archiveError, setArchiveError] = useState("");
  const [livePage, setLivePage] = useState<LivePage | null>(null);
  const [ageMs, setAgeMs] = useState<number | null>(null);
  const [paused, setPaused] = useState(false);
  const [more, setMore] = useState(false);
  const [pageAfter, setPageAfter] = useState(-1);
  const [revision, setRevision] = useState(0);
  const [pageSize, setPageSize] = useState(500);
  const [skipped, setSkipped] = useState(0);
  const received = useRef<{ at: number; age: number } | null>(null);
  const rows = useRef<RecordRow[]>([]);
  // History failure/latency cannot delay the separate current-data channel.
  useEffect(() => {
    let closed = false,
      busy = false;
    let controller: AbortController | null = null;
    const load = async () => {
      if (closed || busy || document.hidden) return;
      busy = true;
      controller = new AbortController();
      const deadline = setTimeout(() => controller?.abort(), 2000);
      try {
        const value = await read<Overview>("", controller.signal);
        if (!closed) {
          setOverview(value);
          setArchiveError(value.error || "");
        }
      } catch (e) {
        if (!closed) setArchiveError(String(e));
      } finally {
        clearTimeout(deadline);
        busy = false;
      }
    };
    void load();
    const timer = setInterval(() => void load(), 2000);
    return () => {
      closed = true;
      clearInterval(timer);
      controller?.abort();
    };
  }, [revision]);
  useEffect(() => {
    if (paused) return;
    let closed = false,
      busy = false;
    let controller: AbortController | null = null;
    rows.current = [];
    received.current = null;
    setRecords([]);
    setAgeMs(null);
    setSkipped(0);
    setError("");
    let after = session === LIVE_SESSION ? -1 : pageAfter;
    let stream = "";
    const load = async () => {
      if (closed || busy || document.hidden) return;
      busy = true;
      controller = new AbortController();
      const deadline = setTimeout(() => controller?.abort(), 2000);
      const started = performance.now();
      try {
        const live = session === LIVE_SESSION;
        const page = await read<Page & Partial<LivePage>>(
          live
            ? `/live?after=${after}&limit=${pageSize}&stream=${encodeURIComponent(stream)}`
            : `/sessions/${encodeURIComponent(session)}/records?after=${after}&limit=${pageSize}`,
          controller.signal,
        );
        if (closed) return;
        if (live && page.stream_id && page.stream_id !== stream) {
          rows.current = [];
          stream = page.stream_id;
          setSkipped(0);
        }
        rows.current = (live ? [...rows.current, ...page.records] : page.records).slice(-pageSize);
        after = page.next_after;
        setMore(page.has_more);
        setSkipped((v) => v + (page.skipped_in_live_view || 0));
        setRecords(rows.current);
        if (live) {
          const value = page as LivePage;
          setLivePage(value);
          received.current = value.current
            ? {
                at: performance.now(),
                age:
                  Math.max(0, (value.server_ns - value.current.received_ns) / 1e6) +
                  performance.now() -
                  started,
              }
            : null;
        }
        setError("");
      } catch (e) {
        if (!closed) setError(String(e));
      } finally {
        clearTimeout(deadline);
        busy = false;
      }
    };
    const tick = () => {
      const point = received.current;
      setAgeMs(point ? point.age + performance.now() - point.at : null);
      if (session === LIVE_SESSION || !rows.current.length) void load();
    };
    void load();
    const timer = setInterval(tick, 250);
    return () => {
      closed = true;
      clearInterval(timer);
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
    archiveError,
    livePage,
    ageMs,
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
