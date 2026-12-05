import { apiPath } from "../../shared/api";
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
  retained?: boolean;
  manifest: Payload;
};
export type Overview = {
  active_id: string | null;
  finalizing_id?: string | null;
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
  const response = await fetch(apiPath(`/telemetry${path}`), { signal, cache: "no-store" });
  const data = await response.json();
  if (!response.ok)
    throw new Error(data.error?.message || data.detail || `HTTP ${response.status}`);
  return data;
}

export const LIVE_SESSION = "@live";
export type LivePage = Page & {
  stream_id: string;
  finalizing_id?: string | null;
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
  const [displayedPage, setDisplayedPage] = useState<{
    session: string;
    records: RecordRow[];
    more: boolean;
  } | null>(null);
  const [error, setError] = useState("");
  const [archiveError, setArchiveError] = useState("");
  const [livePage, setLivePage] = useState<LivePage | null>(null);
  const [ageMs, setAgeMs] = useState<number | null>(null);
  const [paused, setPaused] = useState(false);
  const [pageAfter, setPageAfter] = useState(-1);
  const [revision, setRevision] = useState(0);
  const [overviewRevision, setOverviewRevision] = useState(0);
  const [confirmedOverview, setConfirmedOverview] = useState<{
    revision: number;
    refresh: number;
  } | null>(null);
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
          setConfirmedOverview({ revision, refresh: overviewRevision });
          setArchiveError(value.error || "");
        }
      } catch (e) {
        if (!closed) {
          setConfirmedOverview(null);
          setArchiveError(String(e));
        }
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
  }, [revision, overviewRevision]);
  useEffect(() => {
    if (paused) return;
    let closed = false,
      busy = false;
    let controller: AbortController | null = null;
    rows.current = [];
    received.current = null;
    setDisplayedPage(null);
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
        setSkipped((v) => v + (page.skipped_in_live_view || 0));
        setDisplayedPage({ session, records: rows.current, more: page.has_more });
        if (live) {
          const value = page as LivePage;
          setLivePage(value);
          const receivedAt = performance.now();
          received.current = value.current
            ? {
                at: receivedAt,
                age:
                  Math.max(0, (value.server_ns - value.current.received_ns) / 1e6) +
                  receivedAt -
                  started,
              }
            : null;
          setAgeMs(received.current?.age ?? null);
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
  const currentPage = displayedPage?.session === session ? displayedPage : null;
  return {
    overview,
    session,
    setSession,
    records: currentPage?.records ?? [],
    error,
    setError,
    archiveError,
    livePage,
    ageMs,
    paused,
    setPaused,
    more: currentPage?.more ?? false,
    setPageAfter,
    setRevision,
    refreshOverview: () => setOverviewRevision((value) => value + 1),
    archiveActionsCurrent: confirmedOverview?.revision === revision &&
      confirmedOverview.refresh === overviewRevision,
    pageSize,
    setPageSize,
    skipped,
  };
}
