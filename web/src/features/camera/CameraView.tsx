import type { ComponentChildren } from "preact";
import { Camera, Fingerprint } from "lucide-preact";
import { t } from "../../shared/i18n";
import { frameAgeBound } from "../../shared/latestFrame";
import { DriveStatus, driveFeedback } from "../drive/DriveStatus";
import type { Robot } from "../drive/useRobot";

export function CameraView({
  robot,
  compact = false,
  driving = false,
  driveNotice,
  onDiagnostics,
  onFramePainted,
  cameraAction,
}: {
  robot: Robot;
  compact?: boolean;
  driving?: boolean;
  driveNotice?: ComponentChildren;
  onDiagnostics?: () => void;
  onFramePainted?: (frameId: string) => void;
  cameraAction?: ComponentChildren;
}) {
  const { state, online, image, paintedImage } = robot;
  const live = online && state?.camera.available && robot.displayedFresh;
  const conflict = state?.error === "CAMERA_SOURCE_CONFLICT";
  const displayedAge =
    paintedImage?.capturedAt && state?.camera.captured_at && state.camera.age_s != null
      ? Date.parse(state.camera.captured_at) -
        Date.parse(paintedImage.capturedAt) +
        state.camera.age_s * 1000
      : null;
  return (
    <div class={`camera ${compact ? "compact" : ""}`}>
      <div class="camera-head">
        <span class={driving ? "drive-camera-authority" : ""}>
          <span class={`dot ${(driving ? robot.armed : live) ? "live" : ""}`} />{" "}
          {conflict
            ? <span role="alert">{t("Camera source conflict")}</span>
            : driving ? t(driveFeedback(robot)) : cameraAction ? t("Live camera") : "ROBOT VIEW"}
        </span>
        <span class="camera-source">
          {state?.mode === "synthetic"
            ? t("Scripted OpenCV · kinematic")
            : state?.mode === "simulation"
              ? t(state.simulation?.backend === "hiwonder_sdk_qemu_v1"
                  ? state.simulation.backend_status?.profile_key === "stand-slow"
                    ? "Gazebo RGB · Hiwonder Slow / QEMU"
                    : state.simulation.backend_status?.profile_key === "stand-fast"
                      ? "Gazebo RGB · Hiwonder Fast / QEMU"
                      : state.simulation.backend_status?.profile_key === "joystick-autogait"
                        ? "Gazebo RGB · Hiwonder joystick autogait / QEMU"
                        : "Gazebo RGB · SDK profile unverified"
                  : state.simulation?.backend === "custom_kdl_trot_v1"
                    ? "Gazebo RGB · custom gait"
                    : "Gazebo RGB · backend unverified")
              : state
                ? t(state.control.profile === "ros1_wonderpi_normal_v1" && !state.control.profile_mismatch
                    ? "Hiwonder autogait · RGB"
                    : "Robot relay · RGB")
                : t("Source unavailable")}
        </span>
        {cameraAction}
      </div>
      <div class="camera-image">
        {image ? (
          <img
            src={image.url}
            alt={t("Robot camera view")}
            onLoad={(event) => {
              if (event.currentTarget.currentSrc !== image.url) return;
              robot.imageLoaded(image.id);
              requestAnimationFrame(() =>
                requestAnimationFrame(() => {
                  if (robot.displayed.current !== image.id) return;
                  robot.imagePainted(image.id);
                  onFramePainted?.(image.id);
                  window.dispatchEvent(
                    new CustomEvent("puppypi-camera-painted", {
                      detail: {
                        frame_id: image.id,
                        captured_at: image.capturedAt,
                        age_bound_ms: frameAgeBound(image.hostAgeAtResponseMs, image.transferMs, image.bodyReadyAt),
                        superseded_reads: robot.cameraTransfer?.supersededReads,
                        painted_client_unix_ms: performance.timeOrigin + performance.now(),
                      },
                    }),
                  );
                }),
              );
            }}
            onError={() => robot.imageFailed(image.id)}
          />
        ) : (
          <div class="camera-empty">
            <Camera size={40} />
            <p>{online ? t("Waiting for camera\u2026") : t("Camera disconnected")}</p>
          </div>
        )}

        <div class="camera-caption">
          <span>
            <Camera size={16} /> {live ? t("Front view") : image
              ? t(online ? "Last image · waiting for a fresh frame" : "Last image · connection interrupted")
              : t("No live image")}
          </span>
          <span>
            {state?.mode === "synthetic"
              ? t("Synthetic demo")
              : state?.mode === "simulation"
                ? t("Gazebo simulation")
                : state
                  ? t("Robot relay")
                  : t("Connecting")}
          </span>
        </div>
      </div>
      {driving ? (
        <DriveStatus robot={robot} onDiagnostics={onDiagnostics} notice={driveNotice} />
      ) : (
        <div class="frame-strip">
          <span>
            <Fingerprint size={14} /> {paintedImage?.id.slice(-12) || "—"}
          </span>
          <span>
            {live && displayedAge != null && Number.isFinite(displayedAge)
              ? t("{age} ms at host · displayed frame", {
                  age: Math.max(0, Math.round(displayedAge)),
                })
              : t("No timestamp available")}
          </span>
        </div>
      )}
    </div>
  );
}
