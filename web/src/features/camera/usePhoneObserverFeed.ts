import { useEffect, useRef, useState } from "preact/hooks";
import { api, apiPath } from "../../shared/api";
import { latestFrameReader } from "../../shared/latestFrame";

const statusPollMs = 400;
const requestDeadlineMs = 1500;

type ObserverStatus = {
  session: { id: string; sequence: number } | null;
  available: boolean;
};

export type ObserverFrame = {
  url: string;
  hostAgeAtResponseMs?: number;
  transferMs?: number;
  bodyReadyAt?: number;
};

export function usePhoneObserverFeed() {
  const [availability, setAvailability] = useState<"offline" | "online" | "unavailable">("offline");
  const [displayed, setDisplayed] = useState<ObserverFrame | null>(null);
  const [candidate, setCandidate] = useState<ObserverFrame | null>(null);
  const urls = useRef(new Set<string>());
  const displayedUrl = useRef("");

  const releaseExcept = (keptUrl: string) => {
    for (const url of urls.current) {
      if (url === keptUrl) continue;
      URL.revokeObjectURL(url);
      urls.current.delete(url);
    }
  };
  const decoded = (frame: ObserverFrame) => {
    if (!urls.current.has(frame.url) || frame.url === displayedUrl.current) return;
    displayedUrl.current = frame.url;
    releaseExcept(frame.url);
    setDisplayed(frame);
    setCandidate(null);
  };
  const decodeFailed = (frame: ObserverFrame) => {
    if (frame.url === displayedUrl.current || !urls.current.delete(frame.url)) return;
    URL.revokeObjectURL(frame.url);
    setCandidate(null);
  };

  useEffect(() => {
    let closed = false;
    let statusRequest: AbortController | null = null;
    let source: string | null = null;
    const reader = latestFrameReader(
      async (id, signal) => {
        const startedAt = performance.now();
        const response = await fetch(apiPath(`/observer/${id}`), { signal });
        if (!response.ok) throw new Error("Observer frame unavailable");
        const [session, , sequence] = id.split("/");
        const header = response.headers.get("X-Host-Receipt-Age-Ms");
        const blob = await response.blob();
        const bodyReadyAt = performance.now();
        return {
          blob,
          capturedAt: null,
          frameId: id,
          order: { session, sequence: Number(sequence) },
          hostAgeAtResponseMs: header?.trim() ? Number(header) : undefined,
          transferMs: bodyReadyAt - startedAt,
          bodyReadyAt,
        };
      },
      (frame) => {
        releaseExcept(displayedUrl.current);
        const url = URL.createObjectURL(frame.blob);
        urls.current.add(url);
        setCandidate({
          url,
          hostAgeAtResponseMs: frame.hostAgeAtResponseMs,
          transferMs: frame.transferMs,
          bodyReadyAt: frame.bodyReadyAt,
        });
      },
      // Replaced mailbox entries can return 404 while the source is active.
      // Keep the previous complete preview until a replacement decodes.
      () => {},
      requestDeadlineMs,
    );
    const selectSource = (session: string | null) => {
      if (source === session) return;
      source = session;
      reader.selectSession(session);
      displayedUrl.current = "";
      releaseExcept("");
      setDisplayed(null);
      setCandidate(null);
    };
    const load = async () => {
      if (closed || statusRequest) return;
      const request = new AbortController();
      statusRequest = request;
      const deadline = setTimeout(() => request.abort(), requestDeadlineMs);
      try {
        const value = await api<ObserverStatus>("/observer", { signal: request.signal });
        if (closed) return;
        const current = value.available ? value.session : null;
        selectSource(current?.id ?? null);
        setAvailability(current ? "online" : "offline");
        if (current) reader.offer(`${current.id}/frames/${current.sequence}`);
      } catch {
        if (closed) return;
        selectSource(null);
        setAvailability("unavailable");
      } finally {
        clearTimeout(deadline);
        statusRequest = null;
      }
    };
    void load();
    const timer = setInterval(() => void load(), statusPollMs);
    return () => {
      closed = true;
      clearInterval(timer);
      statusRequest?.abort();
      reader.close();
      releaseExcept("");
    };
  }, []);

  return { availability, displayed, candidate, decoded, decodeFailed };
}
