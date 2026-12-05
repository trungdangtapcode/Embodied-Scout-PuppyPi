import { useEffect, useLayoutEffect, useRef, useState } from "preact/hooks";
import { t } from "../../shared/i18n";
import {
  drawTrackingPair,
  loadTrackingPair,
  TrackingAssetError,
  type AnnotationOptions,
  type TrackingPair,
} from "./trackingPair";
import type { DisplayObservation } from "./trackingTypes";

const identity = (frame: DisplayObservation) => `${frame.generation}:${frame.sequence}`;
const samePixels = (a: DisplayObservation, b: DisplayObservation) =>
  a.image_sha === b.image_sha && a.mask_sha === b.mask_sha && a.frame_id === b.frame_id;

export function TrackingFrameView({
  frame,
  sessionId,
  generation,
  enabled,
  terminal,
  status,
  maxAgeS,
  options,
}: {
  frame: DisplayObservation;
  sessionId: string;
  generation: number;
  enabled: boolean;
  terminal: boolean;
  status: string;
  maxAgeS: number;
  options: AnnotationOptions;
}) {
  const canvas = useRef<HTMLCanvasElement>(null),
    back = useRef<HTMLCanvasElement | null>(null);
  const pair = useRef<TrackingPair | null>(null);
  const pending = useRef<DisplayObservation | null>(null);
  const offered = useRef<DisplayObservation | null>(null);
  const inflight = useRef<{ frame: DisplayObservation; controller: AbortController } | null>(null);
  const disposed = useRef(false),
    paused = useRef(!enabled),
    seenActive = useRef(enabled),
    historyOffered = useRef(false);
  const replacements = useRef(0),
    version = useRef(0),
    paintedKey = useRef("");
  const [displayed, setDisplayed] = useState<DisplayObservation | null>(null),
    [loading, setLoading] = useState(false),
    [error, setError] = useState(""),
    [retryable, setRetryable] = useState<DisplayObservation | null>(null);
  const [now, setNow] = useState(performance.now());
  const current = useRef({ options, sessionId });
  current.current = { options, sessionId };
  const pumpRef = useRef<() => void>(() => {});
  const raf = useRef(new Set<number>());
  const draw = () => {
    const prepared = pair.current,
      element = canvas.current;
    if (!prepared || !element || disposed.current) return;
    back.current ??= document.createElement("canvas");
    if (
      !drawTrackingPair(
        element,
        back.current,
        prepared,
        current.current.options,
        `${t("Target")} ${current.current.sessionId.slice(0, 8)}`,
      )
    )
      return;
    const key = identity(prepared.frame);
    if (paintedKey.current === key) return;
    paintedKey.current = key;
    setDisplayed(prepared.frame);
    // A superseded commit cannot acquire paint credit or retain callback resources.
    raf.current.forEach(cancelAnimationFrame);
    raf.current.clear();
    const first = requestAnimationFrame(() => {
      raf.current.delete(first);
      const second = requestAnimationFrame(() => {
        raf.current.delete(second);
        if (disposed.current || pair.current !== prepared || paintedKey.current !== key) return;
        window.dispatchEvent(
          new CustomEvent("puppypi-tracking-painted", {
            detail: {
              ...prepared.frame,
              painted_client_unix_ms: performance.timeOrigin + performance.now(),
            },
          }),
        );
      });
      raf.current.add(second);
    });
    raf.current.add(first);
  };
  const pump = async () => {
    if (disposed.current || inflight.current || !pending.current) return;
    const next = pending.current;
    pending.current = null;
    const controller = new AbortController(),
      token = ++version.current;
    inflight.current = { frame: next, controller };
    setLoading(true);
    setRetryable(null);
    const timeout = setTimeout(() => controller.abort("presentation_timeout"), 5000);
    let prepared: TrackingPair | null = null;
    try {
      const style = getComputedStyle(canvas.current!),
        color = style.getPropertyValue("--instrument-amber").trim();
      const sample = document.createElement("canvas");
      sample.width = sample.height = 1;
      const ctx = sample.getContext("2d")!;
      ctx.fillStyle = color;
      ctx.fillRect(0, 0, 1, 1);
      const rgba = ctx.getImageData(0, 0, 1, 1).data;
      prepared = await loadTrackingPair(next, controller.signal, [rgba[0], rgba[1], rgba[2]]);
      if (disposed.current || controller.signal.aborted || version.current !== token) {
        prepared.release();
        return;
      }
      const old = pair.current;
      pair.current = prepared;
      try {
        draw();
      } catch (failure) {
        pair.current = old;
        prepared.release();
        throw failure;
      }
      old?.release();
      setError("");
    } catch (failure) {
      if (
        !disposed.current &&
        version.current === token &&
        (!paused.current || terminal || !seenActive.current)
      ) {
        const timedOut = controller.signal.reason === "presentation_timeout";
        if (timedOut || failure instanceof TrackingAssetError) setRetryable(next);
        setError(
          timedOut
            ? t("Tracking image update timed out. Last complete result retained.")
            : (failure as Error).message,
        );
      }
    } finally {
      clearTimeout(timeout);
      if (inflight.current?.controller === controller) inflight.current = null;
      if (!disposed.current) {
        setLoading(false);
        pumpRef.current();
      }
    }
  };
  pumpRef.current = () => void pump();
  useLayoutEffect(() => {
    if (enabled) seenActive.current = true;
    const justPaused = !enabled && !paused.current;
    paused.current = !enabled;
    if (justPaused) {
      pending.current = null;
      version.current++;
      inflight.current?.controller.abort("tracking_paused");
      raf.current.forEach(cancelAnimationFrame);
      raf.current.clear();
    }
    if (!enabled) {
      if (pair.current || seenActive.current || historyOffered.current) return;
      historyOffered.current = true;
    }
    if (frame.generation !== generation) {
      setRetryable(null);
      setError(t("Tracking result belongs to another generation."));
      return;
    }
    const known = [
      pair.current?.frame,
      inflight.current?.frame,
      pending.current,
      offered.current,
    ].filter(Boolean) as DisplayObservation[];
    const duplicate = known.find((other) => identity(other) === identity(frame));
    if (duplicate) {
      if (!samePixels(duplicate, frame)) {
        setRetryable(null);
        setError(t("Tracking observation identity has conflicting image or mask."));
      }
      return;
    }
    if (offered.current && frame.sequence <= offered.current.sequence) return;
    offered.current = frame;
    if (pending.current) replacements.current++;
    pending.current = frame;
    pumpRef.current();
  }, [frame, enabled, generation]);
  useEffect(() => {
    disposed.current = false;
    const observer = new ResizeObserver(() => draw());
    observer.observe(canvas.current!);
    const timer = setInterval(() => setNow(performance.now()), 200);
    return () => {
      disposed.current = true;
      version.current++;
      pending.current = null;
      inflight.current?.controller.abort("tracking_view_closed");
      pair.current?.release();
      pair.current = null;
      observer.disconnect();
      clearInterval(timer);
      raf.current.forEach(cancelAnimationFrame);
      raf.current.clear();
    };
  }, []);
  useEffect(() => draw(), [options.mask, options.outline, options.box]);
  const canRetry =
    terminal &&
    !loading &&
    retryable !== null &&
    frame.generation === generation &&
    identity(retryable) === identity(frame) &&
    samePixels(retryable, frame);
  const retry = () => {
    if (!canRetry || disposed.current || inflight.current || pending.current) return;
    pending.current = frame;
    pumpRef.current();
  };
  const age = displayed
    ? Math.max(0, displayed.display_age_s * 1000 + displayed.requestMs + now - displayed.receivedAt)
    : null;
  const historical =
    !enabled || !!error || !!displayed?.stale || (age !== null && age > maxAgeS * 1000);
  return (
    <section
      class="tracking-evidence"
      aria-label={t("Paired tracking evidence")}
      data-sequence={displayed?.sequence}
      data-frame-id={displayed?.frame_id}
      data-image-sha={displayed?.image_sha}
      data-mask-sha={displayed?.mask_sha}
      data-loading={loading}
      data-pending={pending.current ? 1 : 0}
      data-replacements={replacements.current}
    >
      <header class="tracking-evidence-head">
        <span class={historical ? "tracking-historical" : ""}>
          {t(
            !displayed
              ? error
                ? "Tracking evidence unavailable"
                : "Loading first tracking result…"
              : displayed.observation_state === "initialization_only"
                ? "Initialization evidence"
                : historical
                  ? "Historical evidence"
                  : "Tracking evidence",
          )}
        </span>
        <span>{loading && displayed ? t("Updating") : status}</span>
      </header>
      <div class="tracking-evidence-image">
        <canvas
          ref={canvas}
          role="img"
          aria-label={t("Actual tracking mask on its processed frame")}
        />
        {(!displayed || error) && (
          <div class={displayed ? "tracking-evidence-error" : "tracking-empty"}>
            <div class="tracking-evidence-message">
              <span role={error ? "alert" : undefined}>
                {error || t("Loading paired model evidence…")}
              </span>
              {canRetry && (
                <button class="button secondary" onClick={retry}>
                  {t("Retry image")}
                </button>
              )}
            </div>
          </div>
        )}
      </div>
      <footer class="tracking-evidence-strip">
        <span>
          {displayed
            ? `${t("Frame")} ${displayed.sequence} · ${displayed.frame_id.slice(-10)}`
            : t("No complete pair yet")}
        </span>
        <span>
          {displayed
            ? `${Math.round(displayed.step_s * 1000)} ms ${t("model")} · ${Math.round(age!)} ms ${t("estimated age")}`
            : ""}
        </span>
      </footer>
      {displayed?.foreground_pixels === 0 && (
        <span class="tracking-no-foreground">{t("No foreground mask in this observation")}</span>
      )}
    </section>
  );
}
