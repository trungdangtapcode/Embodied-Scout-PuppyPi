import { useRef } from "preact/hooks";
import { t } from "../../shared/i18n";
import type { WorldPose } from "./WorldSceneCanvas";

type DragState = {
  x: number;
  y: number;
  button: number;
  moved: boolean;
};

type Props = {
  pose: WorldPose;
  jpegB64: string | null;
  depthB64: string | null;
  previewMode: "rgb" | "depth";
  emptyText: string;
  rendering?: boolean;
  canRender?: boolean;
  onPoseChange: (nextPose: WorldPose, interactive: boolean) => void;
  onPoseCommit?: (finalPose: WorldPose) => void;
  altRgb?: string;
  altDepth?: string;
  compact?: boolean;
  hudMeta?: string;
  onToggleMode?: () => void;
  onSnapToRobot?: (() => void) | null;
  snapToLastPose?: boolean;
};

function clampPitch(deg: number): number {
  return Math.max(-80, Math.min(80, Math.round(deg * 10) / 10));
}

function wrapYaw(deg: number): number {
  let y = ((deg + 180) % 360 + 360) % 360 - 180;
  return Math.round(y * 10) / 10;
}

function movePoseLocal(
  pose: WorldPose,
  fwdDelta: number,
  rightDelta: number,
  downDelta: number,
): WorldPose {
  const yaw = (pose.yaw_deg * Math.PI) / 180;
  const pitch = (pose.pitch_deg * Math.PI) / 180;
  const fx = Math.sin(yaw) * Math.cos(pitch);
  const fy = -Math.sin(pitch);
  const fz = Math.cos(yaw) * Math.cos(pitch);
  const rx = Math.cos(yaw);
  const rz = -Math.sin(yaw);
  return {
    ...pose,
    x: Math.round((pose.x + fx * fwdDelta + rx * rightDelta) * 1000) / 1000,
    y: Math.round((pose.y + fy * fwdDelta + downDelta) * 1000) / 1000,
    z: Math.round((pose.z + fz * fwdDelta + rz * rightDelta) * 1000) / 1000,
  };
}

/** Interactive GPU-rendered 3DGS camera viewport: drag to look/pan, wheel to dolly, WASD/arrows to fly. */
export function Interactive3DGSView({
  pose,
  jpegB64,
  depthB64,
  previewMode,
  emptyText,
  rendering = false,
  canRender = false,
  onPoseChange,
  onPoseCommit,
  altRgb = "3DGS rendered pose preview",
  altDepth = "3DGS rendered depth preview",
  compact = false,
  hudMeta = "",
  onToggleMode,
  onSnapToRobot = null,
  snapToLastPose = false,
}: Props) {
  const dragRef = useRef<DragState | null>(null);
  const latestPoseRef = useRef<WorldPose>(pose);
  latestPoseRef.current = pose;

  const imgB64 = previewMode === "depth" && depthB64 ? depthB64 : jpegB64;

  const handlePointerDown = (e: PointerEvent) => {
    if (!canRender) return;
    if (e.button === 1) e.preventDefault();
    (e.currentTarget as HTMLElement).focus?.();
    dragRef.current = { x: e.clientX, y: e.clientY, button: e.button, moved: false };
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
  };

  const handlePointerMove = (e: PointerEvent) => {
    const d = dragRef.current;
    if (!d || !canRender) return;
    const dx = e.clientX - d.x;
    const dy = e.clientY - d.y;
    if (Math.hypot(dx, dy) < 2 && !d.moved) return;
    d.moved = true;
    d.x = e.clientX;
    d.y = e.clientY;
    const cur = latestPoseRef.current;
    let next: WorldPose;
    if (d.button === 1 || d.button === 2 || e.shiftKey || (e.buttons & 4) !== 0) {
      // Middle-drag, right-drag or Shift+drag translates camera in view plane
      next = movePoseLocal(cur, 0, -dx * 0.004, -dy * 0.004);
    } else {
      // Grab-drag: pull scene under pointer -> opposite yaw, positive pitch on downward drag
      next = {
        ...cur,
        yaw_deg: wrapYaw(cur.yaw_deg - dx * 0.28),
        pitch_deg: clampPitch(cur.pitch_deg + dy * 0.22),
      };
    }
    latestPoseRef.current = next;
    onPoseChange(next, true);
  };

  const finishDrag = () => {
    const d = dragRef.current;
    dragRef.current = null;
    if (d?.moved && onPoseCommit) {
      onPoseCommit(latestPoseRef.current);
    }
  };

  const handleWheel = (e: WheelEvent) => {
    if (!canRender) return;
    e.preventDefault();
    const step = e.deltaY < 0 ? 0.16 : -0.16;
    const next = movePoseLocal(latestPoseRef.current, step, 0, 0);
    latestPoseRef.current = next;
    onPoseChange(next, true);
  };

  const stepMove = (fwd: number, right: number, down: number) => {
    if (!canRender) return;
    const next = movePoseLocal(latestPoseRef.current, fwd, right, down);
    latestPoseRef.current = next;
    onPoseChange(next, false);
  };

  const handleKeyDown = (e: KeyboardEvent) => {
    if (!canRender) return;
    const k = e.key.toLowerCase();
    const scale = e.shiftKey ? 2.5 : 1.0;
    let next: WorldPose | null = null;
    const cur = latestPoseRef.current;
    if (k === "w") next = movePoseLocal(cur, 0.18 * scale, 0, 0);
    else if (k === "s") next = movePoseLocal(cur, -0.18 * scale, 0, 0);
    else if (k === "a") next = movePoseLocal(cur, 0, -0.15 * scale, 0);
    else if (k === "d") next = movePoseLocal(cur, 0, 0.15 * scale, 0);
    else if (k === "q") next = movePoseLocal(cur, 0, 0, -0.1 * scale);
    else if (k === "e") next = movePoseLocal(cur, 0, 0, 0.1 * scale);
    else if (e.key === "ArrowLeft") next = { ...cur, yaw_deg: wrapYaw(cur.yaw_deg - 6) };
    else if (e.key === "ArrowRight") next = { ...cur, yaw_deg: wrapYaw(cur.yaw_deg + 6) };
    else if (e.key === "ArrowUp") next = { ...cur, pitch_deg: clampPitch(cur.pitch_deg + 5) };
    else if (e.key === "ArrowDown") next = { ...cur, pitch_deg: clampPitch(cur.pitch_deg - 5) };
    if (next) {
      e.preventDefault();
      latestPoseRef.current = next;
      onPoseChange(next, false);
    }
  };

  return (
    <div
      class={compact ? "world-3dgs-viewport compact" : "world-3dgs-viewport"}
      tabIndex={0}
      role="application"
      aria-label={compact ? "Interactive Target 3DGS Preview" : "Interactive 3DGS Render Viewport"}
      onMouseDown={(e) => {
        if (e.button === 1) e.preventDefault();
      }}
      onAuxClick={(e) => {
        if (e.button === 1) e.preventDefault();
      }}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={finishDrag}
      onPointerCancel={finishDrag}
      onContextMenu={(e) => e.preventDefault()}
      onWheel={handleWheel}
      onKeyDown={handleKeyDown}
    >
      {imgB64 ? (
        <img
          src={`data:image/jpeg;base64,${imgB64}`}
          alt={previewMode === "depth" && depthB64 ? altDepth : altRgb}
          draggable={false}
        />
      ) : (
        <span class="muted world-3dgs-empty">{emptyText}</span>
      )}
      {!compact && (
        <>
          <div class="world-canvas-hud">
            <span class="world-hud-pill">
              Drag: look · Middle/Right-drag: pan · Scroll/WASD: move
            </span>
            <div class="world-3dgs-hud-actions">
              {rendering && <span class="world-hud-pill">Rendering…</span>}
              {hudMeta && <span class="world-hud-pill">{hudMeta}</span>}
              {depthB64 && onToggleMode && (
                <button
                  type="button"
                  class="button secondary world-hud-btn"
                  onPointerDown={(e) => e.stopPropagation()}
                  onClick={onToggleMode}
                >
                  {previewMode === "rgb" ? "Show Depth" : "Show RGB"}
                </button>
              )}
              {onSnapToRobot && (
                <button
                  type="button"
                  class="button secondary world-hud-btn"
                  onPointerDown={(e) => e.stopPropagation()}
                  onClick={onSnapToRobot}
                >
                  {t(snapToLastPose ? "Snap to last pose" : "Snap to robot")}
                </button>
              )}
            </div>
          </div>
          <div class="world-3dgs-footer-hud">
            <span class="world-hud-pill">
              {`X ${pose.x.toFixed(2)} · Y ${pose.y.toFixed(2)} · Z ${pose.z.toFixed(2)} m · Yaw ${pose.yaw_deg.toFixed(0)}°`}
            </span>
            {canRender && (
              <div class="world-3dgs-fly-pad" aria-label="3DGS Fly Controls">
                <button
                  type="button"
                  class="button secondary world-hud-btn"
                  title="Strafe left (A)"
                  onPointerDown={(e) => e.stopPropagation()}
                  onClick={() => stepMove(0, -0.2, 0)}
                >
                  ← A
                </button>
                <button
                  type="button"
                  class="button secondary world-hud-btn"
                  title="Move forward (W)"
                  onPointerDown={(e) => e.stopPropagation()}
                  onClick={() => stepMove(0.22, 0, 0)}
                >
                  ↑ W
                </button>
                <button
                  type="button"
                  class="button secondary world-hud-btn"
                  title="Move backward (S)"
                  onPointerDown={(e) => e.stopPropagation()}
                  onClick={() => stepMove(-0.22, 0, 0)}
                >
                  ↓ S
                </button>
                <button
                  type="button"
                  class="button secondary world-hud-btn"
                  title="Strafe right (D)"
                  onPointerDown={(e) => e.stopPropagation()}
                  onClick={() => stepMove(0, 0.2, 0)}
                >
                  D →
                </button>
                <button
                  type="button"
                  class="button secondary world-hud-btn"
                  title="Move up (Q)"
                  onPointerDown={(e) => e.stopPropagation()}
                  onClick={() => stepMove(0, 0, -0.12)}
                >
                  Up Q
                </button>
                <button
                  type="button"
                  class="button secondary world-hud-btn"
                  title="Move down (E)"
                  onPointerDown={(e) => e.stopPropagation()}
                  onClick={() => stepMove(0, 0, 0.12)}
                >
                  Dn E
                </button>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
