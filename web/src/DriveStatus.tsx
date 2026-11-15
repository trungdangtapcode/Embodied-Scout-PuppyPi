import { Activity, Check, Clock3, ChevronRight, RefreshCw } from "lucide-preact";
import { t } from "./i18n";
import type { Robot } from "./useRobot";
import { useState } from "preact/hooks";

export function driveFeedback(robot: Robot): string {
  if (!robot.online) return "Disconnected";
  if (robot.state?.control.fault) return "Physical control fault";
  if (robot.state?.simulation?.fault) return "Simulation control fault";
  if (robot.arming) return "Arming…";
  if (robot.armed) {
    if (robot.heldInput[0] > 0) return "Forward held";
    if (robot.heldInput[0] < 0) return "Reverse held";
    if (robot.heldInput[1] > 0) return "Turn left held";
    if (robot.heldInput[1] < 0) return "Turn right held";
    return "Control armed";
  }
  if (robot.state?.control.armed) return "Another operator has control";
  if (!robot.imageReady || !robot.displayedFresh) return "Waiting for fresh camera";
  if (!robot.state?.control.ready) return "Robot unavailable";
  if (robot.state.control.stop_acknowledged && robot.state.control.last_ack_at)
    return "Stopped · zero acknowledged";
  return "Controls locked";
}

export function DriveFailure({ robot }: { robot: Robot }) {
  const [requesting, setRequesting] = useState(false);
  const [error, setError] = useState("");
  const fault = robot.state?.control.fault;
  const recovery = robot.state?.control.recovery;
  const recovering = requesting || recovery?.state === "pending" || recovery?.state === "checking";
  if (fault) {
    return (
      <div class="drive-failure" role="alert" aria-label={t("Physical control fault")}>
        <strong>
          {fault.code}: {fault.message}
        </strong>
        <button
          class="control-recover"
          disabled={!robot.online || recovering}
          onClick={async () => {
            setRequesting(true);
            setError("");
            try {
              await robot.recoverControl();
            } catch (e) {
              setError(String(e));
            } finally {
              setRequesting(false);
            }
          }}
        >
          <RefreshCw size={16} />
          {t(recovering ? "Confirming stop…" : "Recover connection")}
        </button>
        <span>{t(fault.remedy)}</span>
        <span>
          {t("Recorded at")}: {fault.at}
        </span>
        {(error || recovery?.state === "failed") && (
          <span>{error || `${t("Recovery failed")}: ${recovery?.error}`}</span>
        )}
      </div>
    );
  }
  const simulation = robot.state?.simulation;
  if (simulation?.fault) {
    const context = simulation.control_failure_context;
    return (
      <div class="drive-failure" role="alert" aria-label={t("Simulation control fault")}>
        <strong>{simulation.fault}</strong>
        <span>
          {t(
            "Controls locked. Restart the simulator session, then arm explicitly. Live camera does not mean control is ready.",
          )}
        </span>
        {context && (
          <details>
            <summary>{t("Fault timing")}</summary>
            <span>
              {t("Simulation step")}: {(context.sim_dt_s * 1000).toFixed(0)} ms
              {context.maximum_step_s != null &&
                ` / ${t("Limit")}: ${(context.maximum_step_s * 1000).toFixed(0)} ms`}
              {` · ${t("Joint feedback age")}: ${(context.joint_age_s * 1000).toFixed(1)} ms`}
            </span>
            <span>
              {t("Recorded at")}: {new Date(context.wall_unix_ns / 1e6).toISOString()}
            </span>
          </details>
        )}
      </div>
    );
  }
  if (!robot.controlFailure) return null;
  const code = robot.controlErrorCode;
  const recoveryHint =
    code.includes("STALE_FRAME") || code.includes("FRAME_EXPIRED")
      ? "Release the input. Wait for a fresh displayed image, then arm again."
      : code.includes("STALE_CONTROL") ||
          code.includes("stale_command") ||
          code.includes("command_expired")
        ? "Release the input. The control update expired; wait for the connection to recover, then arm again."
        : "Release the input. Check camera and connection status, then arm explicitly.";
  return (
    <div class="drive-failure" role="alert">
      <strong>
        {code && !robot.controlFailure.startsWith(code) ? `${code}: ` : ""}
        {robot.controlFailure}
      </strong>
      <span>{t(recoveryHint)}</span>
    </div>
  );
}

export function DriveStatus({
  robot,
  onDiagnostics,
}: {
  robot: Robot;
  onDiagnostics?: () => void;
}) {
  const trace = robot.state?.control.trace;
  const current = !!trace && trace.intent_id === robot.diagnostics.intentId;
  const accepted = current && !trace.rejected;
  const acked = accepted && trace.last_ack_sequence === trace.last_sequence;
  const motion = robot.state?.telemetry?.measured_pose;
  const displacement = current && motion?.fresh ? trace.measured_shift_cm : null;
  return (
    <details class="drive-stages" aria-label={t("Command delivery stages")}>
      <summary class="drive-status-summary">
        <span>
          {acked ? `ACK #${trace.last_ack_sequence}` : t(accepted ? "Accepted" : "No input")}
        </span>
        <span>
          {robot.online ? robot.diagnostics.displayFps.toFixed(1) : "—"} FPS ·{" "}
          {robot.displayedAgeBoundMs?.toFixed(0) ?? "—"} ms
        </span>
        <ChevronRight size={16} />
      </summary>
      <div class="drive-stage-details">
        <div class={`drive-stage ${accepted && robot.armed ? "stage-confirmed" : ""}`}>
          <span>{t(robot.armed ? "HOST" : "LAST HOST")}</span>
          <strong>
            {accepted ? (
              <>
                <Check size={12} />
                {t("Accepted")} #{trace.last_sequence}
              </>
            ) : (
              <>
                <Clock3 size={12} />
                {t(robot.moving ? "Waiting" : "No input")}
              </>
            )}
          </strong>
        </div>
        <div class={`drive-stage ${acked && robot.armed ? "stage-confirmed" : ""}`}>
          <span>{t(robot.armed ? "ADAPTER" : "LAST ADAPTER")}</span>
          <strong>
            {current && trace.last_ack_sequence !== null
              ? `ACK #${trace.last_ack_sequence}${acked ? "" : " · " + t(robot.armed ? "Pending" : "Last command unacknowledged")}`
              : t("No matching ACK")}
          </strong>
        </div>
        <div class="drive-stage">
          <span>
            {t(
              robot.state?.mode === "physical"
                ? robot.armed
                  ? "MEASURED MOTION"
                  : "LAST MEASURED SHIFT"
                : robot.armed
                  ? "SIMULATED MOTION"
                  : "LAST SIM SHIFT",
            )}
          </span>
          <strong>
            {displacement !== null
              ? `${displacement.toFixed(1)} cm · ${(trace?.measured_yaw_delta_deg ?? 0).toFixed(1)}°`
              : t("Unavailable")}
          </strong>
        </div>
        <div class="drive-cadence">
          <span>
            {robot.online ? robot.diagnostics.displayFps.toFixed(1) : "—"} {t("display FPS")}
          </span>
          <span>
            {t("Image age bound")}: {robot.displayedAgeBoundMs?.toFixed(0) ?? "—"} ms
          </span>
          <span>
            {t("Input → ACK reply")}: {robot.diagnostics.inputToAdapterReplyMs?.toFixed(0) ?? "—"}{" "}
            ms
          </span>
        </div>
        <button
          class="drive-diagnostics-button"
          aria-label={t("Control diagnostics")}
          title={t("Control diagnostics")}
          onClick={onDiagnostics}
        >
          <Activity size={18} />
        </button>
      </div>
    </details>
  );
}
