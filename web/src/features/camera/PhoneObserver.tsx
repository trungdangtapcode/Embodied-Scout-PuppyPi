import { useEffect, useState } from "preact/hooks";
import { t } from "../../shared/i18n";
import { frameAgeBound } from "../../shared/latestFrame";
import { type ObserverFrame, usePhoneObserverFeed } from "./usePhoneObserverFeed";
import { usePhoneObserverPublisher } from "./usePhoneObserverPublisher";

const availabilityLabels = {
  offline: "No external camera",
  online: "External camera online",
  unavailable: "Camera status unavailable",
};

function ObserverFrameAge({ frame }: { frame: ObserverFrame | null }) {
  const [, refresh] = useState(0);
  const running = frame !== null;
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(() => refresh((tick) => tick + 1), 200);
    return () => clearInterval(timer);
  }, [running]);
  const age = frameAgeBound(frame?.hostAgeAtResponseMs, frame?.transferMs, frame?.bodyReadyAt);
  return Number.isFinite(age)
    ? t("Displayed frame age ≤ {age} ms since host receipt", { age: Math.ceil(age) })
    : t("Displayed frame age —");
}

export function PhoneObserver() {
  const { availability, displayed, candidate, decoded, decodeFailed } = usePhoneObserverFeed();
  const { status, error, video, start, stop } = usePhoneObserverPublisher();
  return (
    <section class="phone-observer panel">
      <div class="section-title">
        <h2>{t("Phone observer")}</h2>
        <span class={`badge ${availability === "online" ? "green" : "amber"}`}>
          {t(availabilityLabels[availability])}
        </span>
      </div>
      <p class="muted">
        {t(
          "Open this page on a second paired phone to share its camera. This view does not control the robot or infer its position.",
        )}
      </p>
      {error && (
        <p class="banner" role="alert">
          {t(error)}
        </p>
      )}
      <div class="observer-preview">
        {!displayed && <p>{t("Waiting for an external camera frame")}</p>}
        {[displayed, candidate].map(
          (frame) =>
            frame && (
              <img
                key={frame.url}
                src={frame.url}
                alt={t("External phone camera")}
                hidden={frame === candidate}
                onLoad={(event) => {
                  if (event.currentTarget.currentSrc === frame.url) decoded(frame);
                }}
                onError={() => decodeFailed(frame)}
              />
            ),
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
        <button class="button primary" disabled={status !== "idle"} onClick={() => void start()}>
          {t(status === "starting" ? "Starting camera…" : "Share this phone camera")}
        </button>
        <button class="button secondary" disabled={status === "idle"} onClick={stop}>
          {t("Stop sharing")}
        </button>
      </div>
      <p class="muted">
        <ObserverFrameAge frame={displayed} /> ·{" "}
        {t("Capture clock: phone · host offset unknown · no calibration")}
      </p>
    </section>
  );
}
