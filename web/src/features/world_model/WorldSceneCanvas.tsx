import { useEffect, useRef, useState } from "preact/hooks";
import { t } from "../../shared/i18n";

export type WorldPose = {
  x: number;
  y: number;
  z: number;
  yaw_deg: number;
  pitch_deg: number;
};

export type WorldCameraMarker = WorldPose & {
  kf_idx: number;
  frame_id: number;
};

export type WorldSessionMarker = {
  agent_id: string;
  state: string;
  pose: WorldPose | null;
  last_lost?: boolean;
  consecutive_lost?: number;
};

// The ingest session remains ACTIVE while the tracker seeks a match.
export function trackingIsLost(session?: WorldSessionMarker) {
  return Boolean(session?.last_lost || (session?.consecutive_lost ?? 0) > 0);
}

function poseLabel(session: WorldSessionMarker) {
  const status = trackingIsLost(session) ? t("LOST · last pose") : session.state;
  return `${session.agent_id} (${status})`;
}

export type NavGridData = {
  width: number;
  height: number;
  resolution: number;
  origin_x: number;
  origin_z: number;
  y_floor?: number;
  metric_scale_est?: number;
  cells: number[][];
  frontiers: Array<{ x: number; z: number; yaw_deg: number; size_cells: number }>;
  assignments?: Record<string, { x: number; z: number; yaw_deg: number; size_cells: number } | null>;
};

type Props = {
  points: number[][];
  cameras: WorldCameraMarker[];
  sessions: WorldSessionMarker[];
  placedPose: WorldPose;
  viewMode: "topdown" | "orbit";
  navGrid?: NavGridData | null;
  onPlaceXZ: (x: number, z: number) => void;
};

const AGENT_COLORS = ["#22d3ee", "#f472b6", "#a3e635", "#facc15"];

export function WorldSceneCanvas({
  points,
  cameras,
  sessions,
  placedPose,
  viewMode,
  navGrid = null,
  onPlaceXZ,
}: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [orbit, setOrbit] = useState({ yaw: 0.45, pitch: 0.42, zoom: 1.0, panX: 0, panY: 0 });
  const [canvasSizeTick, setCanvasSizeTick] = useState(0);
  const dragRef = useRef<{ x: number; y: number; button: number; moved: boolean } | null>(null);
  const projParamsRef = useRef<{ cx: number; cy: number; scale: number; mx: number; mz: number }>({
    cx: 200,
    cy: 150,
    scale: 60,
    mx: 0,
    mz: 1.5,
  });

  useEffect(() => {
    const el = canvasRef.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => setCanvasSizeTick((n) => n + 1));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    const w = Math.max(200, Math.round(rect.width * dpr));
    const h = Math.max(150, Math.round(rect.height * dpr));
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.fillStyle = "#0d131a";
    ctx.fillRect(0, 0, w, h);

    // Compute scene center & bounds strictly from mapped scene geometry (points, cameras, active agents)
    // so clicking to move placedPose never shifts/rescales the map underneath the cursor.
    let hasBounds = false;
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    let minZ = Infinity;
    let maxZ = -Infinity;
    const expandBounds = (x: number, y: number, z: number) => {
      if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(z)) return;
      hasBounds = true;
      minX = Math.min(minX, x);
      maxX = Math.max(maxX, x);
      minY = Math.min(minY, y);
      maxY = Math.max(maxY, y);
      minZ = Math.min(minZ, z);
      maxZ = Math.max(maxZ, z);
    };
    for (const c of cameras) {
      expandBounds(c.x, c.y, c.z);
    }
    for (const s of sessions) {
      if (s.pose) expandBounds(s.pose.x, s.pose.y, s.pose.z);
    }
    const sampleStep = Math.max(1, Math.floor(points.length / 400));
    for (let i = 0; i < points.length; i += sampleStep) {
      const [px, py, pz] = points[i];
      if (!Number.isFinite(px) || !Number.isFinite(py) || !Number.isFinite(pz)) continue;
      if (Math.abs(px) > 50 || Math.abs(py) > 50 || Math.abs(pz) > 50) continue;
      expandBounds(px, py, pz);
    }
    if (!hasBounds) {
      minX = 0;
      maxX = 0;
      minY = 0;
      maxY = 0;
      minZ = 0;
      maxZ = 0;
    }

    const mx = 0.5 * (minX + maxX);
    const my = 0.5 * (minY + maxY);
    const mz = 0.5 * (minZ + maxZ);
    const span = Math.max(2.0, maxX - minX, maxZ - minZ, maxY - minY);
    const baseScale = (Math.min(w, h) * 0.78) / span;
    const scale = baseScale * orbit.zoom;
    const bufScaleX = rect.width > 0 ? w / rect.width : dpr;
    const bufScaleY = rect.height > 0 ? h / rect.height : dpr;
    const cx = w * 0.5 + orbit.panX * bufScaleX;
    const cy = h * 0.5 + orbit.panY * bufScaleY;
    projParamsRef.current = { cx, cy, scale, mx, mz };

    const cyaw = Math.cos(orbit.yaw);
    const syaw = Math.sin(orbit.yaw);
    const cpitch = Math.cos(orbit.pitch);
    const spitch = Math.sin(orbit.pitch);

    const project = (px: number, py: number, pz: number): [number, number, number] => {
      if (viewMode === "topdown") {
        // +X right, +Z forward (up on screen -> -Z screen Y)
        return [cx + (px - mx) * scale, cy - (pz - mz) * scale, pz];
      }
      // 3D Orbit: centered at (mx, my, mz), camera-up is -Y
      const dx = px - mx;
      const dy = -(py - my);
      const dz = pz - mz;
      const rx = dx * cyaw + dz * syaw;
      const rz1 = -dx * syaw + dz * cyaw;
      const ry = dy * cpitch - rz1 * spitch;
      const depth = dy * spitch + rz1 * cpitch + span * 1.4;
      const persp = Math.max(0.2, (span * 1.4) / Math.max(0.3, depth));
      return [cx + rx * scale * persp, cy - ry * scale * persp, depth];
    };

    // Grid lines (1m spacing in topdown)
    ctx.strokeStyle = "rgba(148, 163, 184, 0.14)";
    ctx.lineWidth = Math.max(1, dpr);
    const gStart = Math.floor(-span);
    const gEnd = Math.ceil(span);
    for (let g = gStart; g <= gEnd; g++) {
      const gx = Math.round(mx) + g;
      const gz = Math.round(mz) + g;
      const [x1, y1] = project(gx, my, Math.round(mz) + gStart);
      const [x2, y2] = project(gx, my, Math.round(mz) + gEnd);
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x2, y2);
      ctx.stroke();

      const [x3, y3] = project(Math.round(mx) + gStart, my, gz);
      const [x4, y4] = project(Math.round(mx) + gEnd, my, gz);
      ctx.beginPath();
      ctx.moveTo(x3, y3);
      ctx.lineTo(x4, y4);
      ctx.stroke();
    }

    // Optional Top-Down 2D Occupancy Grid & Frontiers overlay from 3DGS Gaussians
    if (viewMode === "topdown" && navGrid && navGrid.width > 0 && navGrid.height > 0) {
      const cellPx = Math.max(1.5, navGrid.resolution * scale);
      for (let gz = 0; gz < navGrid.height; gz++) {
        const row = navGrid.cells[gz];
        if (!row) continue;
        const wz = navGrid.origin_z + (gz + 0.5) * navGrid.resolution;
        for (let gx = 0; gx < navGrid.width; gx++) {
          const val = row[gx];
          if (val < 0) continue;
          const wx = navGrid.origin_x + (gx + 0.5) * navGrid.resolution;
          const [sx, sy] = project(wx, my, wz);
          ctx.fillStyle = val === 100 ? "rgba(249, 115, 22, 0.36)" : "rgba(34, 197, 94, 0.16)";
          ctx.fillRect(sx - cellPx * 0.5, sy - cellPx * 0.5, cellPx, cellPx);
        }
      }
      for (const fr of navGrid.frontiers || []) {
        const [sx, sy] = project(fr.x, my, fr.z);
        ctx.fillStyle = "#c084fc";
        ctx.beginPath();
        ctx.arc(sx, sy, 4.5 * dpr, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Draw 3DGS colored points
    const ptSize = Math.max(1.5, 2.2 * dpr);
    for (let i = 0; i < points.length; i++) {
      const p = points[i];
      const [sx, sy] = project(p[0], p[1], p[2]);
      if (sx < -4 || sx > w + 4 || sy < -4 || sy > h + 4) continue;
      const r = Math.round(Math.max(0, Math.min(1, p[3])) * 255);
      const g = Math.round(Math.max(0, Math.min(1, p[4])) * 255);
      const b = Math.round(Math.max(0, Math.min(1, p[5])) * 255);
      ctx.fillStyle = `rgb(${r},${g},${b})`;
      ctx.fillRect(sx - ptSize * 0.5, sy - ptSize * 0.5, ptSize, ptSize);
    }

    // Draw camera trajectory & keyframe heading ticks
    if (cameras.length > 0) {
      ctx.strokeStyle = "rgba(96, 165, 250, 0.7)";
      ctx.lineWidth = 1.6 * dpr;
      ctx.beginPath();
      cameras.forEach((cam, idx) => {
        const [sx, sy] = project(cam.x, cam.y, cam.z);
        if (idx === 0) ctx.moveTo(sx, sy);
        else ctx.lineTo(sx, sy);
      });
      ctx.stroke();

      for (const cam of cameras) {
        const [sx, sy] = project(cam.x, cam.y, cam.z);
        ctx.fillStyle = "#93c5fd";
        ctx.beginPath();
        ctx.arc(sx, sy, 2.6 * dpr, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    const drawRobotArrow = (
      pose: WorldPose,
      color: string,
      label: string,
      radiusScale = 1.0,
      labelOffsetY = -12,
    ) => {
      const [sx, sy] = project(pose.x, pose.y, pose.z);
      const yawRad = (pose.yaw_deg * Math.PI) / 180;
      const fwdLen = 0.35;
      const [fx, fy] = project(
        pose.x + Math.sin(yawRad) * fwdLen,
        pose.y,
        pose.z + Math.cos(yawRad) * fwdLen,
      );
      ctx.strokeStyle = color;
      ctx.lineWidth = 2.4 * dpr;
      ctx.beginPath();
      ctx.moveTo(sx, sy);
      ctx.lineTo(fx, fy);
      ctx.stroke();

      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(sx, sy, 5.2 * dpr * radiusScale, 0, Math.PI * 2);
      ctx.fill();

      ctx.font = `600 ${Math.round(11 * dpr)}px sans-serif`;
      const padX = 5 * dpr;
      const boxH = 16 * dpr;
      const textW = ctx.measureText(label).width;
      const lx = Math.min(w - textW - padX * 2 - 4 * dpr, Math.max(4 * dpr, sx + 9 * dpr));
      const ly = Math.min(h - boxH - 4 * dpr, Math.max(4 * dpr, sy + labelOffsetY * dpr - boxH * 0.5));
      ctx.fillStyle = "rgba(10, 15, 22, 0.88)";
      ctx.fillRect(lx, ly, textW + padX * 2, boxH);
      ctx.strokeStyle = color;
      ctx.lineWidth = 1 * dpr;
      ctx.strokeRect(lx, ly, textW + padX * 2, boxH);
      ctx.fillStyle = "#f8fafc";
      ctx.fillText(label, lx + padX, ly + 11.5 * dpr);
    };

    // Draw live robot sessions
    sessions.forEach((s, idx) => {
      if (!s.pose) return;
      const col = trackingIsLost(s) ? "#f87171" : AGENT_COLORS[idx % AGENT_COLORS.length];
      drawRobotArrow(s.pose, col, poseLabel(s), 0.9, -12 - idx * 18);
    });

    // Draw interactive operator placement gizmo below marker so labels never collide
    drawRobotArrow(placedPose, "#fb923c", "Target", 1.1, 14);
  }, [points, cameras, sessions, placedPose, viewMode, navGrid, orbit, canvasSizeTick]);

  const handlePointerDown = (e: PointerEvent) => {
    if (e.button === 1) e.preventDefault();
    dragRef.current = { x: e.clientX, y: e.clientY, button: e.button, moved: false };
    (e.currentTarget as HTMLCanvasElement).setPointerCapture(e.pointerId);
  };

  const handlePointerMove = (e: PointerEvent) => {
    const d = dragRef.current;
    if (!d) return;
    const dx = e.clientX - d.x;
    const dy = e.clientY - d.y;
    const isMiddlePan = d.button === 1 || (e.buttons & 4) !== 0;
    if (Math.hypot(dx, dy) > (isMiddlePan ? 1 : 4)) d.moved = true;
    if (isMiddlePan && d.moved) {
      d.x = e.clientX;
      d.y = e.clientY;
      setOrbit((o) => ({
        ...o,
        panX: o.panX + dx,
        panY: o.panY + dy,
      }));
    } else if (viewMode === "orbit" && d.moved) {
      d.x = e.clientX;
      d.y = e.clientY;
      setOrbit((o) => ({
        ...o,
        yaw: o.yaw + dx * 0.01,
        pitch: Math.max(-1.2, Math.min(1.4, o.pitch + dy * 0.01)),
      }));
    }
  };

  const handlePointerUp = (e: PointerEvent) => {
    const d = dragRef.current;
    dragRef.current = null;
    if (!d || d.moved) return;
    if (e.button !== 0 && e.button !== 2) return;
    if (viewMode === "topdown" && canvasRef.current) {
      const canvas = canvasRef.current;
      const rect = canvas.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      const sx = (e.clientX - rect.left) * (canvas.width / rect.width);
      const sy = (e.clientY - rect.top) * (canvas.height / rect.height);
      const { cx, cy, scale, mx, mz } = projParamsRef.current;
      const worldX = mx + (sx - cx) / scale;
      const worldZ = mz - (sy - cy) / scale;
      onPlaceXZ(Number(worldX.toFixed(2)), Number(worldZ.toFixed(2)));
    }
  };

  const handleWheel = (e: WheelEvent) => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.12 : 0.89;
    setOrbit((o) => ({ ...o, zoom: Math.max(0.3, Math.min(5.0, o.zoom * factor)) }));
  };

  const isViewMoved = orbit.panX !== 0 || orbit.panY !== 0 || Math.abs(orbit.zoom - 1.0) > 0.02;

  return (
    <div class="world-canvas-wrap">
      <canvas
        ref={canvasRef}
        aria-label="3D World Map Canvas"
        aria-description={sessions.filter((s) => s.pose).map(poseLabel).join(", ")}
        onMouseDown={(e) => {
          if (e.button === 1) e.preventDefault();
        }}
        onAuxClick={(e) => {
          if (e.button === 1) e.preventDefault();
        }}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onContextMenu={(e) => e.preventDefault()}
        onWheel={handleWheel}
      />
      <div class="world-canvas-hud">
        <span class="world-hud-pill">
          {viewMode === "topdown"
            ? "Top-Down: click to place · middle-drag: pan · scroll: zoom"
            : "3D Orbit: drag to rotate · middle-drag: pan · scroll: zoom"}
        </span>
        <div class="world-3dgs-hud-actions">
          {isViewMoved && (
            <button
              type="button"
              class="button secondary world-hud-btn"
              onPointerDown={(e) => e.stopPropagation()}
              onClick={() => setOrbit((o) => ({ ...o, zoom: 1.0, panX: 0, panY: 0 }))}
            >
              Center
            </button>
          )}
          <span class="world-hud-pill">
            {points.length} pts · {cameras.length} kfs
          </span>
        </div>
      </div>
      {navGrid && (
        <div class="world-canvas-legend">
          <span><i style="background:#22c55e" />Free</span>
          <span><i style="background:#f97316" />Obstacle</span>
          <span><i style="background:#c084fc" />Frontier</span>
          <span><i style="background:#fb923c" />Target</span>
        </div>
      )}
    </div>
  );
}
