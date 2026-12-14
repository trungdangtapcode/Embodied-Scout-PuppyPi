import { useEffect, useLayoutEffect, useRef, useState } from "preact/hooks";
import { ArrowUp, ArrowDown, ArrowLeft, ArrowRight, LockKeyhole, Square } from "lucide-preact";
import { t } from "../../shared/i18n";
import type { Robot } from "./useRobot";
import { DriveFailure, driveFeedback } from "./DriveStatus";

export function DrivePad({ robot }: { robot: Robot }) {
  // The original Hiwonder joystick sends fixed turns and 5..25 cm/s forward speeds.
  const control = robot.state?.control;
  const driveDisabled = control?.enabled === false;
  const cameraExpired = robot.online && !control?.fault && !robot.state?.simulation?.fault &&
    robot.imageReady && !robot.displayedFresh;
  const waitingForFrame = robot.armed && !robot.moving && !robot.driveFrameReady;
  // A short wait for the next exposure may end and return within one
  // second. Keep the explanation steady while the controls change state.
  const continuous = robot.armed && control?.continuous_drive;
  const showArmHint = driveDisabled || cameraExpired || waitingForFrame || continuous;
  const canSteer = robot.armed && robot.online && robot.displayedFresh &&
    !waitingForFrame && (!robot.controlUpdatesDelayed || robot.moving);
  const wonderPi = control?.profile === "ros1_wonderpi_normal_v1";
  const maxCap = wonderPi ? 1 : 0.6;
  const [selectedCap, setCap] = useState<number | null>(null);
  const cap = Math.min(selectedCap ?? maxCap, maxCap);
  const vendor = control?.drive_mode === "vendor_joystick";
  const maxForward = control?.max_forward_cm_s ?? 0;
  const minForward = control?.min_forward_cm_s ?? 0;
  const [speed, setSpeed] = useState<number | null>(null);
  const vendorSpeed = speed ?? control?.default_forward_cm_s ?? maxForward;
  const forwardScale = vendor ? (maxForward > 0 ? vendorSpeed / maxForward : 0) : cap;
  const turnScale = vendor ? 1 : cap;
  const [mode, setMode] = useState<"buttons" | "stick">("buttons");
  const [offset, setOffset] = useState([0, 0]);
  const pointer = useRef<number | null>(null);
  const neutral = () => {
    pointer.current = null;
    setOffset([0, 0]);
    robot.hold(0, 0);
  };
  // Revoke an expired hold during commit. A deferred neutral effect could
  // otherwise run after the next JPEG loaded and submitted the old input.
  useLayoutEffect(() => {
    if (!canSteer) neutral();
  }, [canSteer]);
  useEffect(() => () => robot.hold(0, 0), []);
  const update = (event: PointerEvent, element: HTMLElement) => {
    if (event.pointerId !== pointer.current) return;
    const r = element.getBoundingClientRect(),
      radius = r.width / 2;
    let x = (event.clientX - r.left - radius) / radius;
    let y = (event.clientY - r.top - radius) / radius;
    const scale = Math.max(1, Math.hypot(x, y));
    x /= scale;
    y /= scale;
    setOffset([x, y]);
    if (vendor) {
      const axis = (value: number) => (Math.abs(value) > 0.35 ? Math.sign(value) : 0);
      robot.hold(-axis(y) * forwardScale, -axis(x) * turnScale);
    } else {
      robot.hold(-y * cap, -x * cap);
    }
  };
  const acceptedMotion = !!(
    robot.state?.control.command.vx_cm_s || robot.state?.control.command.yaw_rate_rad_s
  );
  const feedback = (
    <span class="drive-authority" role="status" aria-label={t("Control feedback")}>
      {t(robot.armed ? driveFeedback(robot) : robot.arming ? "Arming…" : "Locked")}
    </span>
  );
  const directions = [
    { key: "up", f: 1, turn: 0, icon: ArrowUp, title: "Forward" },
    { key: "left", f: 0, turn: 1, icon: ArrowLeft, title: "Turn left" },
    { key: "down", f: -1, turn: 0, icon: ArrowDown, title: "Reverse" },
    { key: "right", f: 0, turn: -1, icon: ArrowRight, title: "Turn right" },
  ];
  return (
    <div class={`panel control-panel ${robot.armed ? "is-armed" : "is-locked"}`}>
      <DriveFailure robot={robot} />
      <div class="drive-mode" aria-label={t("Input mode")}>
        {(["buttons", "stick"] as const).map((value) => (
          <button
            aria-pressed={mode === value}
            onClick={() => {
              neutral();
              setMode(value);
            }}
          >
            {t(value === "buttons" ? "Buttons" : "Joystick")}
          </button>
        ))}
      </div>
      {mode === "stick" ? (
        <div
          class="drive-stick"
          role="group"
          aria-label={t("Proportional joystick")}
          aria-disabled={!canSteer}
          aria-describedby={continuous && !canSteer ? "drive-arm-hint" : undefined}
          style={{ touchAction: "none" }}
          onPointerDown={(e) => {
            if (!canSteer || pointer.current !== null) return;
            e.preventDefault();
            pointer.current = e.pointerId;
            e.currentTarget.setPointerCapture(e.pointerId);
            update(e, e.currentTarget);
          }}
          onPointerMove={(e) => update(e, e.currentTarget)}
          onPointerUp={(e) => {
            if (pointer.current === e.pointerId) neutral();
          }}
          onPointerCancel={(e) => {
            if (pointer.current === e.pointerId) neutral();
          }}
          onLostPointerCapture={(e) => {
            if (pointer.current === e.pointerId) neutral();
          }}
        >
          <span class="stick-cross" />
          <span
            class="stick-knob"
            style={{ transform: `translate(${offset[0] * 48}px,${offset[1] * 48}px)` }}
          />
          <span class="stick-label">{t("Release to stop")}</span>
        </div>
      ) : (
        <div class={`dpad ${robot.moving ? "moving" : ""}`}>
          <div class="dpad-center">{feedback}</div>
          {directions.map((d) => (
            <button
              class={`direction ${d.key}`}
              aria-label={t(d.title)}
              aria-describedby={continuous && !canSteer ? "drive-arm-hint" : undefined}
              aria-pressed={
                robot.armed &&
                (d.f !== 0
                  ? Math.sign(robot.heldInput[0]) === d.f
                  : Math.sign(robot.heldInput[1]) === d.turn)
              }
              disabled={!canSteer}
              onPointerDown={(e) => {
                if (pointer.current !== null) return;
                e.preventDefault();
                pointer.current = e.pointerId;
                e.currentTarget.setPointerCapture(e.pointerId);
                robot.hold(d.f * forwardScale, d.turn * turnScale);
              }}
              onPointerUp={(e) => {
                if (pointer.current === e.pointerId) neutral();
              }}
              onPointerCancel={(e) => {
                if (pointer.current === e.pointerId) neutral();
              }}
              onLostPointerCapture={(e) => {
                if (pointer.current === e.pointerId) neutral();
              }}
              onKeyDown={(e) => {
                if ((e.key === " " || e.key === "Enter") && !e.repeat) {
                  e.preventDefault();
                  robot.hold(d.f * forwardScale, d.turn * turnScale);
                }
              }}
              onKeyUp={(e) => {
                if (e.key === " " || e.key === "Enter") neutral();
              }}
              onBlur={neutral}
            >
              <d.icon size={20} />
            </button>
          ))}
        </div>
      )}
      {vendor ? (
        <label class="speed-cap">
          {t("Joystick speed")} <output>{t("{speed} cm/s", { speed: vendorSpeed })}</output>
          <input
            aria-label={t("Joystick speed")}
            type="range"
            min={minForward}
            max={maxForward}
            step="1"
            value={vendorSpeed}
            disabled={robot.moving}
            onInput={(e) => {
              neutral();
              setSpeed(Number(e.currentTarget.value));
            }}
          />
        </label>
      ) : (
        <label class="speed-cap">
          {t("Speed cap")} <output>{Math.round(cap * 100)}%</output>
          <input
            aria-label={t("Speed cap")}
            type="range"
            min="0.2"
            max={maxCap}
            step="0.1"
            value={cap}
            disabled={robot.moving}
            onInput={(e) => {
              neutral();
              setCap(Number(e.currentTarget.value));
            }}
          />
        </label>
      )}
      <div class="command-readout" aria-label={t("Host command, not measured speed")}>
        <span>{t(acceptedMotion ? "HOST ACCEPTED" : "HOST COMMAND")}</span>
        <strong>
          {robot.state?.control.command.vx_cm_s.toFixed(1) ?? "—"} <small>cm/s</small>
        </strong>
        <span class="command-yaw">
          {t("Turn")} {robot.state?.control.command.yaw_rate_rad_s.toFixed(2) ?? "—"} rad/s
        </span>
      </div>
      <div class="drive-arm-actions">
        <button
          class="button primary wide"
          aria-describedby={showArmHint ? "drive-arm-hint" : undefined}
          disabled={!robot.armed && !robot.canArm}
          onClick={() => (robot.armed ? robot.disarm() : robot.arm())}
        >
          {robot.armed ? <Square size={16} /> : <LockKeyhole size={16} />}{" "}
          {t(robot.arming ? "Arming…" : robot.armed ? "Disarm and stop" : "Arm controls")}
        </button>
        <p id="drive-arm-hint" class="hint" aria-hidden={!showArmHint}>
          {t(driveDisabled
            ? "Drive disabled for this session"
            : continuous
            ? "Dimmed controls need a fresh image or status update."
            : waitingForFrame
            ? "Armed. Waiting for the next camera image."
            : "Displayed image is too old. Waiting for a fresh frame.")}
        </p>
      </div>
    </div>
  );
}
