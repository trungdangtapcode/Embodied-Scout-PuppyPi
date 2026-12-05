import { useEffect, useRef, useState } from "preact/hooks";
import { api, apiPath } from "../../shared/api";

type Publication = {
  controller: AbortController;
  stream?: MediaStream;
  sessionId?: string;
};

const requestDeadlineMs = 3000;
const uploadIntervalMs = 500;

async function requestWhileSharing<T>(
  lifetime: AbortSignal,
  timeout: string,
  send: (signal: AbortSignal) => Promise<T>,
): Promise<T> {
  const request = new AbortController();
  const cancel = () => request.abort();
  if (lifetime.aborted) cancel();
  lifetime.addEventListener("abort", cancel, { once: true });
  const deadline = setTimeout(() => request.abort(new Error(timeout)), requestDeadlineMs);
  try {
    return await send(request.signal);
  } finally {
    clearTimeout(deadline);
    lifetime.removeEventListener("abort", cancel);
  }
}

function closeSession(id: string) {
  void api(`/observer/${id}`, { method: "DELETE", keepalive: true }).catch(() => {});
}

export function usePhoneObserverPublisher() {
  const [status, setStatus] = useState<"idle" | "starting" | "sending">("idle");
  const [error, setError] = useState("");
  const video = useRef<HTMLVideoElement>(null);
  const active = useRef<Publication | null>(null);

  const stop = () => {
    const share = active.current;
    if (!share) return;
    active.current = null;
    share.controller.abort();
    share.stream?.getTracks().forEach(track => track.stop());
    if (video.current) video.current.srcObject = null;
    setStatus("idle");
    if (share.sessionId) closeSession(share.sessionId);
  };

  useEffect(() => {
    const hidden = () => {
      if (document.hidden) stop();
    };
    document.addEventListener("visibilitychange", hidden);
    window.addEventListener("pagehide", stop);
    return () => {
      stop();
      document.removeEventListener("visibilitychange", hidden);
      window.removeEventListener("pagehide", stop);
    };
  }, []);

  const start = async () => {
    if (active.current) return;
    const share: Publication = { controller: new AbortController() };
    const lifetime = share.controller.signal;
    active.current = share;
    setStatus("starting");
    setError("");
    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error("Phone camera requires HTTPS or localhost and browser camera permission.");
      }
      const media = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 640 },
          height: { ideal: 480 },
        },
        audio: false,
      });
      if (lifetime.aborted) {
        media.getTracks().forEach(track => track.stop());
        return;
      }
      share.stream = media;
      const preview = video.current!;
      preview.srcObject = media;
      await preview.play();
      if (lifetime.aborted) return;

      const { session } = await requestWhileSharing(
        lifetime, "Phone camera session start timed out.",
        signal => api<{ session: { id: string } }>("/observer", { method: "POST", signal }),
      );
      if (lifetime.aborted) {
        closeSession(session.id);
        return;
      }
      share.sessionId = session.id;
      setStatus("sending");
      let sequence = 0;
      const canvas = document.createElement("canvas");
      const context = canvas.getContext("2d")!;
      // Capture and upload one image at a time. No frame waits in a queue.
      while (!lifetime.aborted) {
        if (!preview.videoWidth) throw new Error("Phone camera has no decoded frame.");
        const scale = Math.min(1, 640 / preview.videoWidth, 480 / preview.videoHeight);
        canvas.width = Math.round(preview.videoWidth * scale);
        canvas.height = Math.round(preview.videoHeight * scale);
        const captured = Date.now();
        context.drawImage(preview, 0, 0, canvas.width, canvas.height);
        const blob = await new Promise<Blob>((resolve, reject) =>
          canvas.toBlob(
            image => image ? resolve(image) : reject(new Error("JPEG encoding failed")),
            "image/jpeg",
            0.75,
          ),
        );
        if (lifetime.aborted) break;
        const path = apiPath(`/observer/${session.id}/frames/${sequence++}?captured_ms=${captured}`);
        await requestWhileSharing(lifetime, "Phone camera upload timed out.", async signal => {
          const response = await fetch(path, {
            method: "PUT",
            body: blob,
            signal,
            headers: { "Content-Type": "image/jpeg" },
          });
          if (!response.ok) {
            const data = await response.json();
            throw new Error(data.error?.message || data.detail || "Phone upload failed");
          }
        });
        await new Promise(resolve => setTimeout(resolve, uploadIntervalMs));
      }
    } catch (failure) {
      if (!lifetime.aborted) {
        setError(failure instanceof Error ? failure.message : String(failure));
        stop();
      }
    }
  };

  return { status, error, video, start, stop };
}
