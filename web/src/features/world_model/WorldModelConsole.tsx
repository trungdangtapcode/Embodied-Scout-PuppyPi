import { useCallback, useEffect, useRef, useState } from "preact/hooks";
import { RefreshCw, Play, Pause, Square, Compass, Save, FolderOpen, Layers, Eye, Maximize2, Minimize2 } from "lucide-preact";
import { api, post } from "../../shared/api";
import { t } from "../../shared/i18n";
import type { Robot } from "../drive/useRobot";
import { useDepthPreview } from "./useDepthPreview";
import { CameraView } from "../camera/CameraView";
import { Interactive3DGSView } from "./Interactive3DGSView";
import {
  WorldSceneCanvas,
  trackingIsLost,
  type NavGridData,
  type WorldCameraMarker,
  type WorldPose,
  type WorldSessionMarker,
} from "./WorldSceneCanvas";
import "./world-model.css";

type SessionInfo = WorldSessionMarker & {
  session_id: string;
  mode: string;
  frames_processed: number;
  lost_count: number;
  active_kf_idx: number | null;
  buffered_frames: number;
  depth_seq?: number;
  depth_range_m?: number[] | null;
};

type WorldOverview = {
  local: {
    enabled: boolean;
    default_agent_id: string;
    streaming_agent_id: string | null;
    stream_state: string;
    stream_hz: number;
    submitted_frames: number;
    integrated_frames?: number;
    integrated_fps?: number | null;
    blur_skips?: number;
    dark_skips?: number;
    lost_frames?: number;
    last_result?: string;
    source?: { image_topic?: string; calibration_sha256?: string };
    duplicate_skips: number;
    last_frame_id: string | null;
    last_step_ms: number | null;
    last_error: string | null;
    last_alignment: Record<string, unknown> | null;
  };
  worker: {
    ready: boolean;
    error?: string;
    message?: string;
    reason?: string;
    map_id?: string;
    map_instance_id?: string;
    frames?: number;
    world_keyframes?: number;
    map_keyframes?: number;
    gaussians?: number;
    fps?: number;
    sessions?: Record<string, SessionInfo>;
  };
};

type CheckpointItem = {
  name: string;
  resumable: boolean;
  num_keyframes?: number;
};

export function WorldModelConsole({ robot }: { robot: Robot }) {
  const [overview, setOverview] = useState<WorldOverview | null>(null);
  const [points, setPoints] = useState<number[][]>([]);
  const [cameras, setCameras] = useState<WorldCameraMarker[]>([]);
  const [checkpoints, setCheckpoints] = useState<CheckpointItem[]>([]);
  const [agentId, setAgentId] = useState("puppypi_1");
  const [sessionMode, setSessionMode] = useState<"auto" | "origin" | "manual_align" | "auto_reloc" | "auto_merge">("auto");
  const [ckptName, setCkptName] = useState("room_v1");
  const [viewMode, setViewMode] = useState<"topdown" | "orbit" | "3dgs">("topdown");
  const [navGrid, setNavGrid] = useState<NavGridData | null>(null);
  const [showNavGrid, setShowNavGrid] = useState(true);
  const [placedPose, setPlacedPose] = useState<WorldPose>({
    x: 0,
    y: 0,
    z: 0,
    yaw_deg: 0,
    pitch_deg: 0,
  });
  const [renderedJpegB64, setRenderedJpegB64] = useState<string | null>(null);
  const [renderedDepthB64, setRenderedDepthB64] = useState<string | null>(null);
  const [renderPreviewMode, setRenderPreviewMode] = useState<"rgb" | "depth">("rgb");
  const [renderedMeta, setRenderedMeta] = useState<string>("");
  const [showLiveDepth, setShowLiveDepth] = useState(true);
  const [alignResult, setAlignResult] = useState<Record<string, unknown> | null>(null);
  const [busy, setBusy] = useState(false);
  const [renderBusy, setRenderBusy] = useState(false);
  const [mapFullscreen, setMapFullscreen] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [pollError, setPollError] = useState<string | null>(null);
  const mapInstance = useRef("");
  const initializedAgent = useRef(false);
  const mapStageRef = useRef<HTMLDivElement | null>(null);
  const refreshAbortRef = useRef<AbortController | null>(null);
  const refreshInFlightRef = useRef(false);
  const lastSceneSigRef = useRef("");
  const mountedRef = useRef(true);
  const renderInFlightRef = useRef(false);
  const pendingRenderRef = useRef<{ pose: WorldPose; interactive: boolean } | null>(null);

  const refresh = useCallback(async (forceScene = false) => {
    if (refreshInFlightRef.current && !forceScene) return;
    if (forceScene && refreshAbortRef.current) {
      refreshAbortRef.current.abort();
    }
    const ctrl = new AbortController();
    refreshAbortRef.current = ctrl;
    refreshInFlightRef.current = true;
    try {
      const ov = await api<WorldOverview>("/world-model", { signal: ctrl.signal });
      if (ctrl.signal.aborted) return;
      setOverview(ov);
      if (!initializedAgent.current && ov.local.default_agent_id) {
        setAgentId(ov.local.default_agent_id);
        initializedAgent.current = true;
      }
      if (ov.local.enabled && ov.worker.ready) {
        const instance = ov.worker.map_instance_id ?? ov.worker.map_id ?? "";
        if (instance !== mapInstance.current) {
          mapInstance.current = instance;
          lastSceneSigRef.current = "";
          pendingRenderRef.current = null;
          setPoints([]);
          setCameras([]);
          setNavGrid(null);
          setRenderedJpegB64(null);
          setRenderedDepthB64(null);
          setRenderedMeta("");
          setAlignResult(null);
        }
        const ckpts = await api<{ checkpoints: CheckpointItem[] }>("/world-model/checkpoints", {
          signal: ctrl.signal,
        });
        if (ctrl.signal.aborted) return;
        setCheckpoints(ckpts.checkpoints || []);
        const sceneSig = `${instance}:${ov.worker.frames ?? 0}:${ov.worker.gaussians ?? 0}`;
        const shouldFetchScene =
          (ov.worker.gaussians || 0) > 0 && (forceScene || sceneSig !== lastSceneSigRef.current);
        if (shouldFetchScene) {
          const [sc, ng] = await Promise.all([
            api<{ points: number[][]; cameras: WorldCameraMarker[] }>(
              "/world-model/scene?max_points=3000",
              { signal: ctrl.signal },
            ),
            api<NavGridData>("/world-model/nav-grid?resolution=0.05&known_cam_height_m=0.12", {
              signal: ctrl.signal,
            }).catch(() => null),
          ]);
          if (ctrl.signal.aborted) return;
          lastSceneSigRef.current = sceneSig;
          setPoints(sc.points || []);
          setCameras(sc.cameras || []);
          if (ng) setNavGrid(ng);
        }
      }
      setPollError(null);
    } catch (err) {
      if ((err as Error)?.name === "AbortError" || ctrl.signal.aborted) return;
      setPollError(err instanceof Error ? err.message : String(err));
    } finally {
      if (refreshAbortRef.current === ctrl) {
        refreshInFlightRef.current = false;
      }
    }
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    void refresh(true);
    const id = window.setInterval(() => {
      void refresh(false);
    }, 2500);
    return () => {
      mountedRef.current = false;
      pendingRenderRef.current = null;
      window.clearInterval(id);
      refreshAbortRef.current?.abort();
      refreshAbortRef.current = null;
      refreshInFlightRef.current = false;
    };
  }, [refresh]);

  useEffect(() => {
    if (!mapFullscreen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setMapFullscreen(false);
        if (document.fullscreenElement) {
          void document.exitFullscreen().catch(() => {});
        }
      }
    };
    const onFsChange = () => {
      if (!document.fullscreenElement) setMapFullscreen(false);
    };
    window.addEventListener("keydown", onKey);
    document.addEventListener("fullscreenchange", onFsChange);
    return () => {
      window.removeEventListener("keydown", onKey);
      document.removeEventListener("fullscreenchange", onFsChange);
    };
  }, [mapFullscreen]);

  const toggleMapFullscreen = () => {
    setMapFullscreen((prev) => {
      const next = !prev;
      if (next) {
        try {
          if (mapStageRef.current?.requestFullscreen && !document.fullscreenElement) {
            void mapStageRef.current.requestFullscreen().catch(() => {});
          }
        } catch {
          /* CSS fixed full-viewport fallback stays active */
        }
      } else if (document.fullscreenElement) {
        void document.exitFullscreen().catch(() => {});
      }
      return next;
    });
  };

  const runAction = async (fn: () => Promise<void>) => {
    setBusy(true);
    setErrorMsg(null);
    try {
      await fn();
      await refresh(true);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  const scheduleRenderAtPose = useCallback(async (pose: WorldPose, interactive = false) => {
    if (renderInFlightRef.current) {
      // Latest-wins coalescing while an active GPU render is in progress
      pendingRenderRef.current = { pose, interactive };
      return;
    }
    renderInFlightRef.current = true;
    if (mountedRef.current) setRenderBusy(true);
    let nextReq: { pose: WorldPose; interactive: boolean } | null = { pose, interactive };
    try {
      while (nextReq && mountedRef.current) {
        const instance = mapInstance.current;
        const reqBody = nextReq.interactive
          ? { ...nextReq.pose, width: 480, height: 360 }
          : nextReq.pose;
        const res = await post<{
          jpeg_b64: string;
          depth_jpeg_b64?: string;
          coverage: number;
          pose: WorldPose;
        }>("/world-model/render", reqBody);
        if (!mountedRef.current || instance !== mapInstance.current) break;
        setRenderedJpegB64(res.jpeg_b64);
        setRenderedDepthB64(res.depth_jpeg_b64 || null);
        setRenderedMeta(`Coverage ${(res.coverage * 100).toFixed(0)}%`);
        nextReq = pendingRenderRef.current;
        pendingRenderRef.current = null;
      }
    } catch (err) {
      if (mountedRef.current) {
        setErrorMsg(err instanceof Error ? err.message : String(err));
      }
    } finally {
      renderInFlightRef.current = false;
      pendingRenderRef.current = null;
      if (mountedRef.current) setRenderBusy(false);
    }
  }, []);

  const renderAtPose = async (pose: WorldPose) => {
    await runAction(async () => {
      await scheduleRenderAtPose(pose, false);
    });
  };

  const alignSession = async (autoReloc: boolean) => {
    await runAction(async () => {
      const res = await post<Record<string, unknown>>("/world-model/sessions/align", {
        agent_id: agentId,
        coarse_pose: autoReloc ? null : placedPose,
        auto_reloc: autoReloc,
        activate: true,
      });
      setAlignResult(res);
      if (res.rendered_preview_b64) {
        setRenderedJpegB64(String(res.rendered_preview_b64));
      }
      if (res.depth_preview_b64) {
        setRenderedDepthB64(String(res.depth_preview_b64));
      }
      if (res.accepted && res.refined_pose) {
        setPlacedPose(res.refined_pose as WorldPose);
        setRenderedMeta(`Aligned (${String(res.inlier_count)} inliers)`);
      }
    });
  };

  const enabled = overview?.local.enabled ?? false;
  const workerReady = overview?.worker.ready ?? false;
  const sessionsList: SessionInfo[] = Object.values(overview?.worker.sessions || {});
  const activeSession = overview?.worker.sessions?.[agentId];
  const trackingLost = trackingIsLost(activeSession);
  const lostFramesRun = activeSession?.consecutive_lost ?? activeSession?.lost_count ?? 0;
  const shownAlignment = alignResult || overview?.local.last_alignment || null;
  const streamState = overview?.local.stream_state || "idle";
  const stream = overview?.local;
  const depth = useDepthPreview({
    enabled: enabled && workerReady && showLiveDepth,
    mapId: overview?.worker.map_instance_id ?? overview?.worker.map_id,
    agentId,
    session: activeSession,
    streaming: streamState === "streaming",
  });
  const activeDepthRange = depth?.range;

  return (
    <section class="panel world-model-shell">
      <div class="world-header-bar">
        <div class="world-header-left">
          <h2>{t("3D World")}</h2>
          <div class="world-btn-row" aria-label="3D World metrics">
            <span class="world-badge">{t("Gaussians")}: {overview?.worker.gaussians ?? 0}</span>
            <span class="world-badge">{t("Keyframes")}: {overview?.worker.world_keyframes ?? 0}</span>
            <span class="world-badge" title={t("Images added per second of active streaming, including network time")}>
              {t("Map average")} {stream?.integrated_fps?.toFixed(2) ?? "—"} FPS
            </span>
            <span class="world-badge" title={t("Frames per second of processing time on the mapping worker")}>
              {t("Worker compute")} {overview?.worker.fps?.toFixed(1) ?? "—"} FPS
            </span>
            <span class="world-badge">{t("Stream")}: {streamState}</span>
            <span class="world-badge">{t("Map")}: {overview?.worker.map_id || "none"}</span>
            {trackingLost && (
              <span class="world-badge lost" title={t("Current run of unmatched frames")}>
                {t("Lost")}: {lostFramesRun}
              </span>
            )}
          </div>
        </div>
        <button class="button secondary" disabled={busy} onClick={() => void refresh(true)}>
          <RefreshCw size={14} /> {t("Refresh")}
        </button>
      </div>

      {!enabled && (
        <div class="banner">
          {t("3D World worker disabled. Start Scout with PUPPYPI_WORLD_MODEL_ENABLED=1 and GPU worker running.")}
        </div>
      )}

      {enabled && !workerReady && (
        <div class="banner">
          {overview?.worker.message || t("ARTDECO GPU worker unavailable.")}
        </div>
      )}

      {trackingLost && (
        <div class="banner" role="status">
          {t("Visual tracking lost ({count} unmatched frames). The marker shows the last known pose. Return to a mapped view or use Auto-relocalize (ASMK).", { count: lostFramesRun })}
        </div>
      )}

      {stream?.last_error && <div class="banner" role="alert">{stream.last_error}</div>}
      {(errorMsg || pollError) && <div class="banner" role="alert">{errorMsg || pollError}</div>}

      <div class="world-model-grid">
        <div class="world-canvas-card">
          <div ref={mapStageRef} class={mapFullscreen ? "world-map-stage is-fullscreen" : "world-map-stage"}>
          <div class="world-toolbar">
            <div class="world-toolbar-group">
              <div class="world-segmented">
                <button
                  class={`button ${viewMode === "topdown" ? "is-active" : "secondary"}`}
                  onClick={() => setViewMode("topdown")}
                >
                  <Layers size={14} /> Top-Down
                </button>
                <button
                  class={`button ${viewMode === "orbit" ? "is-active" : "secondary"}`}
                  onClick={() => setViewMode("orbit")}
                >
                  <Compass size={14} /> 3D Orbit
                </button>
                <button
                  class={`button ${viewMode === "3dgs" ? "is-active" : "secondary"}`}
                  onClick={() => {
                    setViewMode("3dgs");
                    if (workerReady && (overview?.worker.gaussians ?? 0) > 0 && !renderedJpegB64) {
                      void scheduleRenderAtPose(placedPose, false);
                    }
                  }}
                >
                  <Eye size={14} /> 3DGS View
                </button>
              </div>
              <button
                class={`button ${showNavGrid ? "is-active" : "secondary"}`}
                onClick={() => setShowNavGrid((v) => !v)}
              >
                NavGrid
              </button>
              <button
                class={`button ${showLiveDepth ? "is-active" : "secondary"}`}
                onClick={() => setShowLiveDepth((v) => !v)}
              >
                {t("Depth Stream")}
              </button>
            </div>
            <div class="world-toolbar-group">
              <button
                class="button is-primary"
                disabled={busy || !workerReady || (overview?.worker.gaussians ?? 0) === 0}
                onClick={() => void renderAtPose(placedPose)}
              >
                {t("Render 3DGS view")}
              </button>
              <button
                type="button"
                class={`button ${mapFullscreen ? "is-active" : "secondary"}`}
                onClick={toggleMapFullscreen}
              >
                {mapFullscreen ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
                {mapFullscreen ? t("Exit fullscreen") : t("Fullscreen")}
              </button>
            </div>
          </div>

          {viewMode === "3dgs" ? (
            <div class="world-canvas-wrap">
              <Interactive3DGSView
                pose={placedPose}
                jpegB64={renderedJpegB64}
                depthB64={renderedDepthB64}
                previewMode={renderPreviewMode}
                emptyText={trackingLost ? t("Render the last known pose or choose a target.") :
                  t("Click Render 3DGS view or Snap to robot to inspect reconstructed 3DGS.")}
                snapToLastPose={trackingLost}
                rendering={renderBusy}
                canRender={workerReady && (overview?.worker.gaussians ?? 0) > 0}
                hudMeta={renderedMeta}
                onToggleMode={() => setRenderPreviewMode((m) => (m === "rgb" ? "depth" : "rgb"))}
                onSnapToRobot={
                  activeSession?.pose
                    ? () => {
                        const raw = activeSession.pose!;
                        const rp: WorldPose = {
                          x: Math.round(raw.x * 1000) / 1000,
                          y: Math.round(raw.y * 1000) / 1000,
                          z: Math.round(raw.z * 1000) / 1000,
                          yaw_deg: Math.round(raw.yaw_deg * 10) / 10,
                          pitch_deg: Math.round(raw.pitch_deg * 10) / 10,
                        };
                        setPlacedPose(rp);
                        void scheduleRenderAtPose(rp, false);
                      }
                    : null
                }
                onPoseChange={(nextPose, interactive) => {
                  setPlacedPose(nextPose);
                  void scheduleRenderAtPose(nextPose, interactive);
                }}
                onPoseCommit={(finalPose) => {
                  void scheduleRenderAtPose(finalPose, false);
                }}
              />
            </div>
          ) : (
            <WorldSceneCanvas
              points={points}
              cameras={cameras}
              sessions={sessionsList}
              placedPose={placedPose}
              viewMode={viewMode}
              navGrid={showNavGrid ? navGrid : null}
              onPlaceXZ={(x, z) => setPlacedPose((p) => ({ ...p, x, z }))}
            />
          )}
          </div>

          <div class="world-view-compare">
            <div class="world-preview-box">
              <div class="world-preview-head">
                <span>{t("Live robot camera")}</span>
                <span class="world-preview-pill" title={t("Distinct camera frames displayed in this browser")}>
                  RGB · {robot.diagnostics.displayFps.toFixed(1)} FPS
                </span>
              </div>
              <div class="world-preview-frame">
                <CameraView robot={robot} compact />
              </div>
            </div>
            {showLiveDepth && (
              <div class="world-preview-box">
                <div class="world-preview-head">
                  <span>{t("Last estimated depth")}</span>
                  <span class="world-preview-pill">
                    {activeDepthRange && activeDepthRange[1] > 0
                      ? `${activeDepthRange[0].toFixed(2)}–${activeDepthRange[1].toFixed(2)} m`
                      : "MASt3R"}
                  </span>
                </div>
                <div class="world-depth-scale" title="Near (red) to Far (blue)" />
                <div class="world-preview-frame">
                  {depth ? (
                    <img src={depth.url} data-frame-id={depth.frameId} data-depth-seq={depth.seq} alt="Live camera depth map" />
                  ) : (
                    <span class="muted" style="padding:0.5rem;text-align:center;font-size:0.75rem;">
                      {t("Start stream to inspect camera depth.")}
                    </span>
                  )}
                </div>
              </div>
            )}
            <div class="world-preview-box">
              <div class="world-preview-head">
                <span>{t("Target 3DGS")}</span>
                <div class="world-btn-row" style="gap:0.25rem;flex-wrap:nowrap;flex-shrink:0;">
                  {renderedMeta && (
                    <span class="world-preview-pill">{renderedMeta.replace("Coverage ", "")}</span>
                  )}
                  {renderedDepthB64 && (
                    <button
                      type="button"
                      class="button secondary"
                      style="min-height:20px;padding:0.05rem 0.4rem;font-size:0.68rem;"
                      onClick={() => setRenderPreviewMode((m) => (m === "rgb" ? "depth" : "rgb"))}
                    >
                      {renderPreviewMode === "rgb" ? "Depth" : "RGB"}
                    </button>
                  )}
                </div>
              </div>
              <div class="world-preview-frame">
                <Interactive3DGSView
                  compact
                  pose={placedPose}
                  jpegB64={renderedJpegB64}
                  depthB64={renderedDepthB64}
                  previewMode={renderPreviewMode}
                  emptyText={t("Place robot on map and render to preview alignment.")}
                  rendering={renderBusy}
                  canRender={workerReady && (overview?.worker.gaussians ?? 0) > 0}
                  onPoseChange={(nextPose, interactive) => {
                    setPlacedPose(nextPose);
                    void scheduleRenderAtPose(nextPose, interactive);
                  }}
                  onPoseCommit={(finalPose) => {
                    void scheduleRenderAtPose(finalPose, false);
                  }}
                />
              </div>
            </div>
          </div>
        </div>

        <div class="world-controls-card">
          <div class="panel">
            <h3>{t("Map & Stream Session")}</h3>
            {stream && stream.integrated_frames !== undefined && (
              <div class="world-stream-receipts" aria-label="Mapping results">
                <span>{t("Mapped")} <b>{stream.integrated_frames}</b> / {stream.submitted_frames} {t("sent")}</span>
                <span>{t("Blur")} {stream.blur_skips ?? 0}</span>
                <span>{t("Dark")} {stream.dark_skips ?? 0}</span>
                <span title={t("Frames still unmatched after relocalization in this stream")}>
                  {t("Unmatched")} {stream.lost_frames ?? 0}
                </span>
                {stream.last_step_ms != null && <span>{Math.round(stream.last_step_ms)} ms</span>}
                {stream.source?.image_topic && <span>{stream.source.image_topic}</span>}
              </div>
            )}
            <div class="world-session-fields">
              <label>
                Agent ID
                <input
                  type="text"
                  value={agentId}
                  onInput={(e) => setAgentId((e.currentTarget as HTMLInputElement).value)}
                />
              </label>
              <label>
                Session Mode
                <select
                  value={sessionMode}
                  onChange={(e) => setSessionMode((e.currentTarget as HTMLSelectElement).value as typeof sessionMode)}
                >
                  <option value="auto">Auto</option>
                  <option value="origin">Origin (World W)</option>
                  <option value="manual_align">UI Manual Align</option>
                  <option value="auto_reloc">ASMK Auto-Reloc</option>
                  <option value="auto_merge">Multi-Agent Auto-Merge</option>
                </select>
              </label>
            </div>

            <div class="world-btn-grid-2">
              <button
                class="button secondary"
                disabled={busy || !workerReady}
                onClick={() =>
                  void runAction(async () => {
                    await post("/world-model/maps/new", { map_id: ckptName || "room_v1" });
                    setPoints([]);
                    setCameras([]);
                    setNavGrid(null);
                    setRenderedJpegB64(null);
                    setRenderedDepthB64(null);
                    setAlignResult(null);
                  })
                }
              >
                {t("New map")}
              </button>
              <button
                class="button secondary"
                disabled={busy || !workerReady}
                onClick={() =>
                  void runAction(async () => {
                    await post("/world-model/sessions/start", {
                      agent_id: agentId,
                      mode: sessionMode,
                    });
                  })
                }
              >
                {t("Start session")}
              </button>
            </div>

            <div class="world-btn-grid-4">
              <button
                class={`button ${streamState !== "streaming" && workerReady ? "is-primary" : "secondary"}`}
                disabled={busy || !workerReady || streamState === "streaming"}
                onClick={() =>
                  void runAction(async () => {
                    const existing = overview?.worker.sessions?.[agentId];
                    if (!existing) {
                      await post("/world-model/sessions/start", {
                        agent_id: agentId,
                        mode: sessionMode,
                      });
                      const ov = await api<WorldOverview>("/world-model");
                      const created = ov?.worker?.sessions?.[agentId];
                      if (created?.state === "UNALIGNED" && created.mode !== "origin" && created.mode !== "auto_merge") {
                        setErrorMsg(
                          "Loaded map requires alignment before streaming: click Auto-relocalize (ASMK), or place Target and click Align at UI pose (or click New map for a fresh room).",
                        );
                        return;
                      }
                      await post("/world-model/stream/start", { agent_id: agentId });
                    } else if (existing.state === "UNALIGNED" && existing.mode !== "origin" && existing.mode !== "auto_merge") {
                      setErrorMsg(
                        "Session is UNALIGNED: click Auto-relocalize (ASMK), or place Target and click Align at UI pose (or click New map for a fresh room).",
                      );
                    } else if (existing.state === "PAUSED") {
                      await post("/world-model/sessions/resume", {
                        agent_id: agentId,
                        start_stream: true,
                      });
                    } else {
                      await post("/world-model/stream/start", { agent_id: agentId });
                    }
                  })
                }
              >
                <Play size={14} /> {t("Start stream")}
              </button>
              <button
                class="button secondary"
                disabled={busy || !workerReady}
                onClick={() =>
                  void runAction(async () => {
                    await post("/world-model/sessions/pause", { agent_id: agentId });
                  })
                }
              >
                <Pause size={14} /> {t("Pause")}
              </button>
              <button
                class="button secondary"
                disabled={busy || !workerReady}
                onClick={() =>
                  void runAction(async () => {
                    await post("/world-model/sessions/resume", {
                      agent_id: agentId,
                      start_stream: true,
                    });
                  })
                }
              >
                {t("Resume")}
              </button>
              <button
                class="button secondary"
                disabled={busy || !enabled}
                onClick={() =>
                  void runAction(async () => {
                    await post("/world-model/stream/stop", {});
                  })
                }
              >
                <Square size={14} /> {t("Stop")}
              </button>
            </div>
          </div>

          <div class="panel">
            <h3>{t("Human-in-the-Loop Robot Alignment")}</h3>
            <div class="world-pose-inputs">
              <label>
                X (m)
                <input
                  type="number"
                  step="0.05"
                  value={placedPose.x}
                  onInput={(e) => setPlacedPose((p) => ({ ...p, x: Number((e.currentTarget as HTMLInputElement).value) }))}
                />
              </label>
              <label>
                Y down (m)
                <input
                  type="number"
                  step="0.05"
                  value={placedPose.y}
                  onInput={(e) => setPlacedPose((p) => ({ ...p, y: Number((e.currentTarget as HTMLInputElement).value) }))}
                />
              </label>
              <label>
                Z fwd (m)
                <input
                  type="number"
                  step="0.05"
                  value={placedPose.z}
                  onInput={(e) => setPlacedPose((p) => ({ ...p, z: Number((e.currentTarget as HTMLInputElement).value) }))}
                />
              </label>
              <label>
                Yaw (deg)
                <input
                  type="number"
                  step="2"
                  value={placedPose.yaw_deg}
                  onInput={(e) => setPlacedPose((p) => ({ ...p, yaw_deg: Number((e.currentTarget as HTMLInputElement).value) }))}
                />
              </label>
              <label>
                Pitch (deg)
                <input
                  type="number"
                  step="2"
                  value={placedPose.pitch_deg}
                  onInput={(e) => setPlacedPose((p) => ({ ...p, pitch_deg: Number((e.currentTarget as HTMLInputElement).value) }))}
                />
              </label>
            </div>

            <div class="world-btn-grid-2">
              <button
                class="button is-primary"
                disabled={busy || !workerReady || (overview?.worker.world_keyframes ?? 0) === 0}
                onClick={() => void alignSession(false)}
              >
                {t("Align at UI pose")}
              </button>
              <button
                class="button secondary"
                disabled={busy || !workerReady || (overview?.worker.world_keyframes ?? 0) === 0}
                onClick={() => void alignSession(true)}
              >
                {t("Auto-relocalize (ASMK)")}
              </button>
            </div>

            {shownAlignment && (
              <div class={`world-status-chip ${shownAlignment.accepted ? "accepted" : "rejected"}`}>
                {shownAlignment.accepted
                  ? `ACCEPTED · inliers=${String(shownAlignment.inlier_count)} · scale=${Number(shownAlignment.scale ?? 1).toFixed(3)}`
                  : `REJECTED · ${String(shownAlignment.reason || "FAILED")}`}
              </div>
            )}
          </div>

          <div class="panel">
            <h3>{t("Checkpoints & Active Agents")}</h3>
            <div class="world-save-row">
              <input
                type="text"
                aria-label="Checkpoint name"
                value={ckptName}
                onInput={(e) => setCkptName((e.currentTarget as HTMLInputElement).value)}
              />
              <button
                class="button secondary"
                disabled={busy || !workerReady || (overview?.worker.world_keyframes ?? 0) === 0}
                onClick={() =>
                  void runAction(async () => {
                    await post("/world-model/maps/save", { name: ckptName || undefined });
                  })
                }
              >
                <Save size={14} /> {t("Save map")}
              </button>
            </div>

            {checkpoints.length > 0 && (
              <div class="world-ckpt-list">
                {checkpoints.map((c) => (
                  <div class="world-row-item" key={c.name}>
                    <span>
                      {c.name} ({c.num_keyframes ?? "?"} kfs)
                    </span>
                    <button
                      class="button secondary"
                      disabled={busy || !workerReady || !c.resumable}
                      onClick={() =>
                        void runAction(async () => {
                          await post("/world-model/maps/load", { name: c.name });
                          setAlignResult(null);
                        })
                      }
                    >
                      <FolderOpen size={13} /> {t("Load")}
                    </button>
                  </div>
                ))}
              </div>
            )}

            {sessionsList.length > 0 && (
              <div class="world-session-list">
                {sessionsList.map((s) => (
                  <div class="world-row-item" key={s.agent_id}>
                    <span>
                      <strong>{s.agent_id}</strong> · {s.mode} · {s.frames_processed} frames
                      {s.lost_count > 0 && (
                        <span title={t("Initial tracking failures, including frames recovered by relocalization")}>
                          {" · "}{t("Tracker misses {count}", { count: s.lost_count })}
                        </span>
                      )}
                    </span>
                    <span class={`world-badge ${trackingIsLost(s) ? "lost" : s.state.toLowerCase()}`}>
                      {trackingIsLost(s) ? "LOST" : s.state}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
