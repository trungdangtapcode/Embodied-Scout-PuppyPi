import { useEffect, useRef, useState } from "preact/hooks";
import { api, post } from "./api";
import { t } from "./i18n";
import { latestFrameReader } from "./latestFrame";
type Observer = {
  session: null | {
    id: string;
    sequence: number;
    received_at: string | null;
    capture_unix_ms: number | null;
  };
  available: boolean;
  receipt_age_s: number;
  method: string;
};
export function PhoneObserver() {
  const [status, setStatus] = useState<Observer | null>(null),
    [error, setError] = useState(""),
    [sending, setSending] = useState(false),
    [starting, setStarting] = useState(false),
    [url, setUrl] = useState("");
  const video = useRef<HTMLVideoElement>(null),
    stream = useRef<MediaStream | null>(null),
    generation = useRef(0),
    owner = useRef("");
  const urls = useRef(new Set<string>()),
    painted = useRef("");
  const stop = () => {
    generation.current++;
    stream.current?.getTracks().forEach((track) => track.stop());
    stream.current = null;
    setSending(false);
    setStarting(false);
    const id = owner.current;
    owner.current = "";
    if (id) void api(`/observer/${id}`, { method: "DELETE", keepalive: true }).catch(() => {});
  };
  useEffect(() => {
    let closed = false,
      busy = false;
    const reader = latestFrameReader(
      async (id, signal) => {
        const response = await fetch(`/api/observer/${id}`, { signal });
        if (!response.ok) throw new Error("Observer frame unavailable");
        return { blob: await response.blob(), capturedAt: null, frameId: id };
      },
      (frame) => {
        for (const old of urls.current) {
          if (old !== painted.current) {
            URL.revokeObjectURL(old);
            urls.current.delete(old);
          }
        }
        const next = URL.createObjectURL(frame.blob);
        urls.current.add(next);
        setUrl(next);
      },
      () => setUrl(""),
      1500,
    );
    const load = async () => {
      if (busy) return;
      busy = true;
      try {
        const value = await api<Observer>("/observer");
        if (!closed) {
          setStatus(value);
          if (value.available && value.session)
            reader.offer(`${value.session.id}/frames/${value.session.sequence}`);
          else setUrl("");
        }
      } catch (e) {
        if (!closed) setError(String(e));
      } finally {
        busy = false;
      }
    };
    void load();
    const timer = setInterval(() => void load(), 400);
    const hidden = () => {
      if (document.hidden) stop();
    };
    document.addEventListener("visibilitychange", hidden);
    window.addEventListener("pagehide", stop);
    return () => {
      closed = true;
      stop();
      clearInterval(timer);
      reader.close();
      urls.current.forEach((u) => URL.revokeObjectURL(u));
      urls.current.clear();
      document.removeEventListener("visibilitychange", hidden);
      window.removeEventListener("pagehide", stop);
    };
  }, []);
  const start = async () => {
    const version = ++generation.current;
    setStarting(true);
    setError("");
    try {
      if (!navigator.mediaDevices?.getUserMedia)
        throw new Error(
          t("Phone camera requires HTTPS or localhost and browser camera permission."),
        );
      const media = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 640 },
          height: { ideal: 480 },
        },
        audio: false,
      });
      if (generation.current !== version) {
        media.getTracks().forEach((x) => x.stop());
        return;
      }
      stream.current = media;
      video.current!.srcObject = media;
      await video.current!.play();
      const value = await post<Observer>("/observer");
      const id = value.session!.id;
      if (generation.current !== version) {
        void api(`/observer/${id}`, { method: "DELETE" });
        return;
      }
      owner.current = id;
      setSending(true);
      setStarting(false);
      let sequence = 0;
      const canvas = document.createElement("canvas");
      const context = canvas.getContext("2d")!;
      while (generation.current === version) {
        const v = video.current!;
        if (!v.videoWidth) throw new Error(t("Phone camera has no decoded frame."));
        const scale = Math.min(1, 640 / v.videoWidth, 480 / v.videoHeight);
        canvas.width = Math.round(v.videoWidth * scale);
        canvas.height = Math.round(v.videoHeight * scale);
        const captured = Date.now();
        context.drawImage(v, 0, 0, canvas.width, canvas.height);
        const blob = await new Promise<Blob>((resolve, reject) =>
          canvas.toBlob(
            (b) => (b ? resolve(b) : reject(new Error("JPEG encoding failed"))),
            "image/jpeg",
            0.75,
          ),
        );
        if (generation.current !== version) break;
        const response = await fetch(
          `/api/observer/${id}/frames/${sequence++}?captured_ms=${captured}`,
          {
            method: "PUT",
            body: blob,
            signal: AbortSignal.timeout(3000),
            headers: { "Content-Type": "image/jpeg" },
          },
        );
        if (!response.ok) {
          const e = await response.json();
          throw new Error(e.error?.message || e.detail || "Phone upload failed");
        }
        // One capture/upload at a time; there is no replay queue or catch-up loop.
        await new Promise((resolve) => setTimeout(resolve, 500));
      }
    } catch (e) {
      if (generation.current === version) {
        setError(String(e));
        stop();
      }
    }
  };
  return (
    <section class="phone-observer panel">
      <div class="section-title">
        <h2>{t("Phone observer")}</h2>
        <span class={`badge ${status?.available ? "green" : "amber"}`}>
          {t(status?.available ? "External camera online" : "No external camera")}
        </span>
      </div>
      <p class="muted">
        {t(
          "Open this page on a second paired phone to share its camera. This view does not control the robot or infer its position.",
        )}
      </p>
      {error && (
        <p class="banner" role="alert">
          {error}
        </p>
      )}
      <div class="observer-preview">
        {url ? (
          <img
            src={url}
            alt={t("External phone camera")}
            onLoad={() => {
              painted.current = url;
              for (const old of urls.current) {
                if (old !== url) {
                  URL.revokeObjectURL(old);
                  urls.current.delete(old);
                }
              }
            }}
          />
        ) : (
          <p>{t("Waiting for an external camera frame")}</p>
        )}
      </div>
      <video
        ref={video}
        muted
        playsInline
        class="observer-local"
        aria-label={t("Local phone camera preview")}
      />
      <div class="replay-actions">
        <button class="button primary" disabled={starting || sending} onClick={() => void start()}>
          {t(starting ? "Starting camera…" : "Share this phone camera")}
        </button>
        <button class="button secondary" disabled={!sending && !starting} onClick={stop}>
          {t("Stop sharing")}
        </button>
      </div>
      <p class="muted">
        {t("Arrival age")}:{" "}
        {status?.available ? `${Math.round(status.receipt_age_s * 1000)} ms` : "—"} ·{" "}
        {t("Capture clock: phone · host offset unknown · no calibration")}
      </p>
    </section>
  );
}
