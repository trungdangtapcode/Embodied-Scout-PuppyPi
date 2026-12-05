import { useEffect, useState } from "preact/hooks";
import { decodeCameraImage } from "../camera/decodeCameraImage";
import { recordingReadDeadlineMs } from "./recordings";

type ImageResult =
  | { key: string; url: string }
  | { key: string; error: string };

/** Own the selected archive image through transfer, decode and disposal. */
export function useRecordedImage(source: string | null) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<ImageResult | null>(null);
  const key = source ? `${attempt}:${source}` : null;

  useEffect(() => {
    if (!source || key === null) return;
    const request = new AbortController();
    let closed = false;
    let release: (() => void) | undefined;
    const deadline = setTimeout(() => request.abort(), recordingReadDeadlineMs);
    const load = async () => {
      try {
        const response = await fetch(source, { signal: request.signal, cache: "no-store" });
        if (!response.ok) throw new Error(`Recorded image HTTP ${response.status}`);
        const decoded = await decodeCameraImage(await response.blob(), source, request.signal);
        if (closed || request.signal.aborted) {
          decoded.release();
          request.signal.throwIfAborted();
          return;
        }
        release = decoded.release;
        setResult({ key, url: decoded.url });
      } catch {
        const timedOut = request.signal.aborted;
        request.abort();
        if (!closed) {
          setResult({ key, error: timedOut
            ? "Recorded image timed out."
            : "This sample’s source image is unavailable." });
        }
      } finally {
        clearTimeout(deadline);
      }
    };
    void load();
    return () => {
      closed = true;
      clearTimeout(deadline);
      request.abort();
      release?.();
    };
  }, [source, key]);

  const current = result?.key === key ? result : null;
  const error = current && "error" in current ? current.error : null;
  const url = current && "url" in current ? current.url : null;
  return {
    url,
    error,
    loading: key !== null && !current,
    retry: () => setAttempt(value => value + 1),
  };
}
