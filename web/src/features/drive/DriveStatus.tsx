import { Activity, Check, Clock3, ChevronRight, Copy, RefreshCw } from "lucide-preact";
import type { ComponentChildren } from "preact";
import { t } from "../../shared/i18n";
import type { MotionObservation, State } from "../../shared/types";
import type { Robot } from "./useRobot";
import { useEffect, useRef, useState } from "preact/hooks";

const simulationReadinessMessages = new Map([
  ["controller_initializing", "Waiting for the simulator controller to initialize."],
  ["joint_feedback_unavailable", "Waiting for current simulator joint feedback."],
  ["camera_unverified", "Waiting for a simulator frame with a verified timestamp."],
  ["camera_frame_expired", "Camera frames exceed the simulator's Drive age limit."],
  ["camera_intrinsics_unavailable", "Waiting for simulator camera calibration metadata."],
]);

function simulatorReadinessNotice(robot: Robot) {
  const state = robot.state;
  if (!robot.online || !state || state.mode !== "simulation" || state.control.ready) return null;
  const issue = state.connected ? state.simulation?.readiness : null;
  const reason = issue ? simulationReadinessMessages.get(issue.reason) : undefined;
  if (state.control.maintenance) {
    return {
      label: "Simulator maintenance",
      reason: reason ?? "Drive is locked during simulator maintenance.",
      code: reason ? issue?.reason : undefined,
    };
  }
  return reason ? { label: "Simulator Drive not ready", reason, code: issue?.reason } : null;
}

export function driveFeedback(robot: Robot): string {
  if (!robot.online) return "Disconnected";
  if (robot.state && !robot.state.connected && robot.state.error)
    return robot.state.mode === "simulation" ? "Simulator disconnected" : "Robot disconnected";
  if (robot.state?.control.fault) return "Physical control fault";
  if (robot.state?.simulation?.fault) return "Simulation control fault";
  if (robot.state?.control.enabled === false) return "Drive disabled for this session";
  if (robot.arming) return "Arming…";
  if (robot.controlUpdatesDelayed) return "Control updates delayed";
  if (robot.armed) {
    if (robot.heldInput[0] > 0) return "Forward held";
    if (robot.heldInput[0] < 0) return "Reverse held";
    if (robot.heldInput[1] > 0) return "Turn left held";
    if (robot.heldInput[1] < 0) return "Turn right held";
    return "Control armed";
  }
  if (robot.state?.control.armed)
    return robot.state.control.owned ? "Waiting for stop confirmation" : "Another operator has control";
  const notice = simulatorReadinessNotice(robot);
  if (notice) return notice.label;
  if (!robot.imageReady || !robot.displayedFresh) return "Waiting for fresh camera";
  if (!robot.state?.control.ready) return "Robot unavailable";
  if (robot.state.simulation?.recovery?.state === "succeeded")
    return "Controller recovered · Ready to arm";
  if (robot.state.control.stop_acknowledged && robot.state.control.last_ack_at)
    return "Zero command acknowledged";
  return "Controls locked";
}

function DriveIssue({ summary, lines = [], copyDetails = [], label, advisory, children }: {
  summary: string;
  lines?: string[];
  copyDetails?: string[];
  label?: string;
  advisory?: boolean;
  children?: ComponentChildren;
}) {
  const report = [summary, ...lines, ...copyDetails].join("\n");
  const [copied, setCopied] = useState("");
  const [manual, setManual] = useState<{ summary: string; report: string } | null>(null);
  const manualText = manual?.summary === summary ? manual.report : "";
  const text = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    if (manualText) {
      text.current?.focus();
      text.current?.select();
    }
  }, [manualText]);

  return (
    <div class="drive-failure" role={advisory ? "status" : "alert"} aria-label={label}>
      <div class="drive-issue-heading">
        <div class="drive-issue-text">
          <strong>{summary}</strong>
          {lines.map((line, index) => <span key={index}>{line}</span>)}
        </div>
        <button class="drive-copy-error" type="button" aria-label={t(copied === report ? "Copied" : "Copy error")}
          title={t(copied === report ? "Copied" : "Copy error")} onClick={async () => {
          try {
            await navigator.clipboard.writeText(report);
            setManual(null);
            setCopied(report);
          } catch {
            setCopied("");
            setManual({ summary, report });
            if (text.current) {
              text.current.focus();
              text.current.select();
            }
          }
        }}>
          {copied === report ? <Check size={14} /> : <Copy size={14} />}
          <span>{t(copied === report ? "Copied" : "Copy error")}</span>
        </button>
      </div>
      {manualText && <textarea ref={text} class="drive-error-text"
        aria-label={t("Error details. Select and copy this text.")} readOnly value={manualText} rows={2} />}
      {children}
    </div>
  );
}

export function DriveFailure({ robot }: { robot: Robot }) {
  const [requesting, setRequesting] = useState(false);
  const [error, setError] = useState("");
  const fault = robot.state?.control.fault;
  const recovery = robot.state?.control.recovery;
  const recovering = requesting || recovery?.state === "pending" || recovery?.state === "checking";
  if (fault) {
    const lines = [t(fault.remedy), `${t("Recorded at")}: ${fault.at}`];
    if (error || recovery?.state === "failed") lines.push(error || `${t("Recovery failed")}: ${recovery?.error}`);
    return (
      <DriveIssue label={t("Physical control fault")} summary={`${fault.code}: ${fault.message}`} lines={lines}>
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
      </DriveIssue>
    );
  }
  if (robot.state?.control.profile_mismatch) {
    return (
      <DriveIssue summary={t("Drive locked. Start the robot relay with the matching control profile.")} />
    );
  }
  const simulation = robot.state?.simulation;
  if (simulation?.fault) {
    const context = simulation.control_failure_context;
    const sdkTimeout = simulation.fault === "LOCOMOTION_FAILED: ORIGINAL_SDK_FAILED: timed out";
    const sdkRecovery = simulation.recovery;
    const checking =
      requesting || sdkRecovery?.state === "pending" || sdkRecovery?.state === "checking";
    const offerRecovery = sdkRecovery?.available || checking;
    const rpcTimeout = simulation.backend_status?.last_rpc_timeout;
    const clock = simulation.backend_status?.last_clock_fault;
    const title = clock
      ? t(clock.ratio < clock.minimum_ratio ? "Simulator clock too slow" : "Simulator clock too fast")
      : t(sdkTimeout ? "Simulator controller timed out" : "Simulator controller stopped");
    const recoveryMessage = sdkRecovery?.state === "failed" ? t(
      sdkRecovery.error === "ORIGINAL_SDK_WORKER_FAULT: SDK_HEARTBEAT_EXPIRED"
        ? "Recovery failed because the SDK heartbeat expired."
        : "Controller recovery failed.",
    ) : "";
    const responseTiming = rpcTimeout ? `${t("SDK request elapsed")}: ${(rpcTimeout.elapsed_s * 1000).toFixed(1)} ms / ${t("Limit")}: ${(rpcTimeout.limit_s * 1000).toFixed(0)} ms (${rpcTimeout.stage})` : "";
    const clockTiming = clock ? [
      `${t("Simulation/wall clock ratio")}: ${clock.ratio.toFixed(6)} · ${t("Accepted range")}: ${clock.minimum_ratio}–${clock.maximum_ratio}`,
      `${t("Simulated interval")}: ${clock.sim_elapsed_s.toFixed(3)} s · ${t("Wall interval")}: ${clock.wall_elapsed_s.toFixed(3)} s`,
    ] : [];
    const stepTiming = context ? [
      `${t("Simulation step")}: ${(context.sim_dt_s * 1000).toFixed(0)} ms${context.maximum_step_s != null ? ` / ${t("Limit")}: ${(context.maximum_step_s * 1000).toFixed(0)} ms` : ""} · ${t("Joint feedback age")}: ${(context.joint_age_s * 1000).toFixed(1)} ms`,
      `${t("Recorded at")}: ${new Date(context.wall_unix_ns / 1e6).toISOString()}`,
    ] : [];
    const details = [simulation.fault, sdkRecovery?.error, responseTiming, ...clockTiming, ...stepTiming]
      .filter((line): line is string => !!line);
    return (
      <DriveIssue label={t("Simulation control fault")} summary={title}
        lines={recoveryMessage ? [recoveryMessage] : []} copyDetails={details}>
        {offerRecovery ? (
          <button
            class="control-recover"
            disabled={!robot.online || checking}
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
            {t(checking ? "Confirming stop…" : "Recover controller")}
          </button>
        ) : (
          <span>{t("Restart the simulator session on the host to drive again.")}</span>
        )}
        {error && <span>{error}</span>}
        <details>
          <summary>{t("Fault timing")}</summary>
          {details.map((line, index) => <span key={index}>{line}</span>)}
        </details>
      </DriveIssue>
    );
  }
  const notice = simulatorReadinessNotice(robot);
  if (notice) {
    return <DriveIssue advisory label={t(notice.label)} summary={t(notice.reason)}
      copyDetails={notice.code ? [notice.code] : []} />;
  }
  return null;
}

function TransferIssue({ robot }: { robot: Robot }) {
  if (!robot.online) {
    const reason = [robot.controlErrorCode, robot.controlFailure].filter(Boolean).join(": ");
    return <DriveIssue summary={t("Host disconnected. Controls are locked; reconnecting.")}
      copyDetails={reason ? [reason] : []} />;
  }
  if (!robot.controlFailure) return null;
  const code = robot.controlErrorCode;
  if (code === "commissioning_burst_ended") {
    return <DriveIssue summary={robot.controlFailure} advisory />;
  }
  const recoveryHint =
    code.includes("STALE_FRAME") || code.includes("FRAME_EXPIRED")
      ? "Release the input. Wait for a fresh displayed image, then arm again."
      : code.includes("STALE_CONTROL") ||
          code.includes("stale_command") ||
          code.includes("command_expired")
        ? robot.canArm
          ? "Press Arm controls to continue."
          : "Wait for a fresh control update, then arm again."
        : "Release the input. Check camera and connection status, then arm explicitly.";
  const summary = code && !robot.controlFailure.startsWith(code)
    ? `${code}: ${robot.controlFailure}` : robot.controlFailure;
  return <DriveIssue summary={summary} lines={[t(recoveryHint)]} />;
}

export function DriveStatus({
  robot,
  onDiagnostics,
  notice,
}: {
  robot: Robot;
  onDiagnostics?: () => void;
  notice?: ComponentChildren;
}) {
  const trace = robot.state?.control.trace;
  const current = !!trace && trace.intent_id === robot.diagnostics.intentId;
  const accepted = current && !trace.rejected;
  const acked = accepted && trace.last_ack_sequence === trace.last_sequence;
  const linked = robot.online && robot.state?.connected;
  const simulation = robot.state?.mode === "simulation";
  const motion = useCurrentGazeboMotion(robot);
  const motionFresh = simulation ? motion !== null : robot.state?.telemetry?.measured_pose?.fresh;
  const displacement = current && motionFresh ? trace.measured_shift_cm : null;
  // A transient interruption uses the existing status row. Persistent
  // controller faults retain their own recovery controls in the Drive panel.
  const interrupted = !robot.online || (!!robot.controlFailure && !robot.state?.control.fault &&
    !robot.state?.control.profile_mismatch && !robot.state?.simulation?.fault &&
    !simulatorReadinessNotice(robot));
  const hasMessage = interrupted || !!notice;
  return (
    <div class="drive-readout">
      {interrupted ? <TransferIssue robot={robot} /> : notice}
      <details class="drive-stages" aria-label={t("Command delivery stages")}>
        <summary class="drive-status-summary" aria-label={hasMessage ? t("Command delivery stages") : undefined}>
          {!hasMessage && <>
            <span>
              {!linked ? t("No live link")
                : acked ? t(robot.armed ? "ACK #{sequence}" : "Last ACK #{sequence}", { sequence: trace.last_sequence })
                : t(accepted ? "Accepted" : "No input")}
            </span>
            {simulation && <GazeboBodyMotion motion={motion} />}
            <span class="drive-stream-stats" title={robot.displayedAgeBoundMs == null
              ? undefined : `${Math.ceil(robot.displayedAgeBoundMs)} ms`}>
              {linked ? robot.diagnostics.displayFps.toFixed(1) : "—"} FPS ·{" "}
              {robot.displayedAgeBoundMs == null
                ? "—" : (Math.ceil(robot.displayedAgeBoundMs / 100) / 10).toFixed(1)} s
            </span>
          </>}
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
              {linked ? robot.diagnostics.displayFps.toFixed(1) : "—"} {t("display FPS")}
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
    </div>
  );
}

function useCurrentGazeboMotion(robot: Robot) {
  const state = robot.state;
  const motion = state?.telemetry?.measured_pose;
  const image = robot.paintedImage;
  const [expired, setExpired] = useState<MotionObservation | null>(null);
  const hostExpiry = motion?.expires_host_monotonic_ms;
  const clock = image?.hostClock;
  // The host sent the clock header after the browser began the JPEG request.
  // Anchoring the host deadline to request start includes unknown response delay.
  const expiresAt = clock && hostExpiry !== undefined && state
    ? clock.requestStartedAtMs + Math.min(hostExpiry - clock.sentAtMs, state.camera.max_age_s * 1000)
    : NaN;
  useEffect(() => {
    if (!motion?.fresh || !Number.isFinite(expiresAt) || expiresAt <= performance.now()) return;
    const timer = window.setTimeout(() => setExpired(motion), expiresAt - performance.now());
    return () => window.clearTimeout(timer);
  }, [motion, expiresAt]);

  return state && robot.online && state.connected && motion?.fresh && motion !== expired &&
    motion.source === "gazebo_model_states_world_diagnostic_only" && motion.session_id &&
    motion.session_id === state.camera.provenance?.session_id &&
    image?.id.startsWith(motion.session_id + ":") && expiresAt > performance.now() &&
    Number.isFinite(motion.received_unix_ns) && followsStopAcknowledgement(state, motion)
    ? motion : null;
}

function GazeboBodyMotion({ motion }: { motion: MotionObservation | null }) {
  return <span class="drive-body-motion" title={t("Gazebo body motion")}
    data-motion-sample={motion?.received_unix_ns}>
    {motion
      ? t("Body {speed} cm/s · {yaw}°/s", {
          speed: (100 * Math.hypot(motion.twist.vx_m_s, motion.twist.vy_m_s)).toFixed(1),
          yaw: (Math.round(1800 / Math.PI * motion.twist.yaw_rad_s) / 10).toFixed(1),
        })
      : t("Body motion unavailable")}
  </span>;
}

function followsStopAcknowledgement(state: State, motion: MotionObservation) {
  const { armed, stop_acknowledged, last_ack_at } = state.control;
  if (armed || !stop_acknowledged || !last_ack_at) return true;
  return Number(motion.received_unix_ns) / 1e6 >= Date.parse(last_ack_at);
}
