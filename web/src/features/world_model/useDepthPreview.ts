import { useEffect, useRef, useState } from "preact/hooks";
import { apiPath } from "../../shared/api";

interface DepthRequest {
  enabled: boolean;
  mapId?: string;
  agentId: string;
  session?: { session_id: string; depth_seq?: number };
  streaming: boolean;
}

interface Preview {
  identity: string;
  url: string;
  range: [number, number] | null;
  frameId: string | null;
  seq: number;
}

function depthRange(raw: string | null): Preview["range"] {
  const range: unknown = JSON.parse(raw ?? "null");
  if (!Array.isArray(range) || range.length !== 2 || !range.every(Number.isFinite)) return null;
  return [range[0], range[1]];
}

/** A session owns one transfer/decode and at most one request for a newer preview. */
export function useDepthPreview({
  enabled, mapId, agentId, session, streaming,
}: DepthRequest) {
  const sessionId = session?.session_id;
  const identity = enabled && sessionId ? JSON.stringify([mapId, agentId, sessionId]) : "";
  const [preview, setPreview] = useState<Preview | null>(null);
  const request = useRef<((seq?: number) => void) | null>(null);

  useEffect(() => {
    setPreview(null);
    if (!identity || !sessionId) return;
    let active: Preview | null = null;
    let pending = false;
    let busy = false;
    const lifetime = new AbortController();
    const url = apiPath(`/world-model/sessions/${encodeURIComponent(agentId)}/depth`);
    const receive = async (seq?: number) => {
      if (lifetime.signal.aborted || (seq !== undefined && seq <= (active?.seq ?? 0))) return;
      if (busy) {
        pending = true;
        return;
      }
      busy = true;
      let candidate: string | null = null;
      const transfer = new AbortController();
      const abort = () => transfer.abort();
      lifetime.signal.addEventListener("abort", abort);
      const timeout = window.setTimeout(abort, 6000);
      try {
        const params = new URLSearchParams({ session_id: sessionId, after_seq: String(active?.seq ?? 0) });
        const response = await fetch(`${url}?${params}`, { cache: "no-store", signal: transfer.signal });
        if (!response.ok || response.status === 204 || transfer.signal.aborted) return;
        if (response.headers.get("X-Depth-Session") !== sessionId) return;
        const next = Number(response.headers.get("X-Depth-Seq"));
        if (!Number.isSafeInteger(next) || next <= (active?.seq ?? 0)) return;
        const range = depthRange(response.headers.get("X-Depth-Range"));
        const frameId = response.headers.get("X-Depth-Frame-Id");
        candidate = URL.createObjectURL(await response.blob());
        const image = new Image();
        image.src = candidate;
        await image.decode();
        if (transfer.signal.aborted) return;
        const previous = active;
        active = { identity, url: candidate, range, frameId, seq: next };
        candidate = null;
        setPreview(active);
        if (previous) URL.revokeObjectURL(previous.url);
      } catch {
        // Preserve the last complete image and its own scale during a stalled request.
      } finally {
        clearTimeout(timeout);
        lifetime.signal.removeEventListener("abort", abort);
        if (candidate) URL.revokeObjectURL(candidate);
        busy = false;
        if (pending && !lifetime.signal.aborted) {
          pending = false;
          void receive();
        }
      }
    };
    request.current = receive;
    return () => {
      request.current = null;
      lifetime.abort();
      if (active) URL.revokeObjectURL(active.url);
    };
  }, [identity, agentId, sessionId]);

  // A paused session may keep advertising the same preview after a failed
  // GET. On the next real status refresh request it only if still missing.
  useEffect(() => { request.current?.(session?.depth_seq ?? 0); }, [identity, session]);
  useEffect(() => {
    if (!identity || !streaming) return;
    const timer = window.setInterval(() => request.current?.(), 300);
    return () => window.clearInterval(timer);
  }, [identity, streaming]);

  return identity && preview?.identity === identity ? preview : null;
}
