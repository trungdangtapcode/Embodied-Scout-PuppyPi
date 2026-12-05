import { v4 as randomUUID } from "uuid";
import { saveJSON, showExportError } from "../../shared/download";
import { DisclosureSummary } from "../../shared/UIControls";
import { useEffect, useRef, useState } from "preact/hooks";
import { ScanEye, Square } from "lucide-preact";
import { ApiError, api, evidence, post } from "../../shared/api";
import { t } from "../../shared/i18n";
import { frameSession } from "../../shared/latestFrame";
import type { Robot } from "../drive/useRobot";

import { WorkspaceShell } from "../../app/WorkspaceShell";
import { TrackingFrameView } from "./TrackingFrameView";
import { TrackingPromptTools } from "./TrackingPromptTools";
import { TrackingSelection } from "./TrackingSelection";
import { TrackingSessionNotice } from "./TrackingSessionNotice";
import type {
  TrackingSession as Session,
  TrackingOverview as Overview,
  TrackingPromptTool,
} from "./trackingTypes";
import type { AnnotationOptions } from "./trackingPair";
import "./tracking-presentation.css";
const liveSessionPollMs = 125;
const idlePollMs = 250;
const liveOverviewPollMs = 1000;
const statusRequestTimeoutMs = 2500;
const stopRequestTimeoutMs = 2500;
const active = (s: Session) =>
  ["selecting", "preview_pending", "preview_ready", "start_pending", "running"].includes(s.status);

export function TrackingConsole({
  robot, onCamera, stopTarget, onStopTarget,
}: {
  robot: Robot;
  onCamera: () => void;
  stopTarget: string | null;
  onStopTarget: (id: string | null) => void;
}) {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [error, setError] = useState("");
  const [pollError, setPollError] = useState("");
  const [busy, setBusy] = useState(false);
  const [tool, setTool] = useState<TrackingPromptTool>("point");
  const [points, setPoints] = useState<number[][]>([]);
  const [labels, setLabels] = useState<number[]>([]);
  const [box, setBox] = useState<number[] | null>(null);
  const [candidate, setCandidate] = useState(0);
  const [annotations, setAnnotations] = useState<AnnotationOptions>({
    mask: true,
    outline: true,
    box: true,
  });
  const [promptDirty, setPromptDirty] = useState(false);
  const [sourceReady, setSourceReady] = useState("");
  const [previewReady, setPreviewReady] = useState("");
  const [choosingNewTarget, setChoosingNewTarget] = useState(false);
  const [liveFrame, setLiveFrame] = useState("");
  const expectedPreview = useRef("");
  const expectedSource = useRef("");
  const epoch = useRef(0);
  const mutation = useRef(0);
  const stopRequest = useRef<AbortController | null>(null);
  const current = useRef<Session | null>(null);
  current.current = session;
  const stopping = stopTarget !== null && (session === null || session.id === stopTarget);
  const fastPolling = !stopping &&
    (session?.status === "start_pending" || session?.status === "running");

  useEffect(() => {
    let closed = false;
    let lastOverviewAt = -Infinity;
    let request: AbortController | null = null;
    const load = async () => {
      if (request || (mutation.current && !stopping)) return;
      const controller = new AbortController();
      request = controller;
      const timeout = setTimeout(() => controller.abort(), statusRequestTimeoutMs);
      const init = { signal: controller.signal };
      const version = epoch.current;
      try {
        let id = current.current?.id ?? stopTarget;
        if (!fastPolling || performance.now() - lastOverviewAt >= liveOverviewPollMs) {
          const result = await api<Overview>("/tracking", init);
          if (closed || epoch.current !== version) return;
          lastOverviewAt = performance.now();
          setOverview(result);
          id ??= result.sessions[0]?.id;
        }
        if (id) {
          const requested = performance.now();
          const after = current.current?.latest?.sequence ?? -1;
          // Keep observing after an uncertain Stop without extending the worker's lease.
          const s = await api<Session>(
            `/tracking/sessions/${id}?after=${after}${stopping ? "&renew_lease=false" : ""}`,
            init,
          );
          s.presentationTiming = {
            receivedAt: performance.now(),
            requestMs: performance.now() - requested,
          };
          if (!closed && epoch.current === version) {
            const previous = current.current;
            if (previous?.id === s.id && previous.generation > s.generation) return;
            if (s.preview && current.current?.preview?.selected !== s.preview.selected)
              setCandidate(s.preview.selected);
            current.current = s;
            setSession(s);
            if (s.id === stopTarget && !active(s)) stopRequest.current?.abort("confirmed");
          }
        }
        if (!closed && epoch.current === version) setPollError("");
      } catch (e) {
        if (!closed && epoch.current === version)
          setPollError(
            controller.signal.aborted
              ? t("Tracking status request timed out.")
              : (e as Error).message,
          );
      } finally {
        clearTimeout(timeout);
        request = null;
      }
    };
    void load();
    const timer = setInterval(() => {
      if (!document.hidden && robot.online) void load();
    }, fastPolling ? liveSessionPollMs : idlePollMs);
    return () => {
      closed = true;
      clearInterval(timer);
      request?.abort();
    };
  }, [robot.online, fastPolling, stopping, stopTarget]);
  const run = async (work: () => Promise<Session>) => {
    const version = ++epoch.current;
    mutation.current = version;
    setBusy(true);
    setError("");
    try {
      const requested = performance.now();
      const value = await work();
      value.presentationTiming = {
        receivedAt: performance.now(),
        requestMs: performance.now() - requested,
      };
      if (epoch.current !== version) return;
      current.current = value;
      setSession(value);
      if (value.preview) setCandidate(value.preview.selected);
    } catch (e) {
      if (epoch.current === version) setError((e as Error).message);
    } finally {
      if (mutation.current === version) {
        mutation.current = 0;
        setBusy(false);
      }
    }
  };
  const matchesCurrentSource = () =>
    !!liveFrame && frameSession(liveFrame) === frameSession(robot.displayed.current);
  const cameraReady = robot.displayedFresh && matchesCurrentSource();
  const pin = () => {
    const frameId = liveFrame;
    void run(async () => {
      if (!matchesCurrentSource()) throw new Error(t("Wait for a fresh displayed image."));
      const value = await post<Session>("/tracking/anchors", {
        frame_id: frameId,
        request_key: randomUUID(),
      });
      setPoints([]);
      setLabels([]);
      setBox(null);
      setPromptDirty(false);
      onStopTarget(null);
      setChoosingNewTarget(false);
      setLiveFrame("");
      return value;
    });
  };
  const stopTracking = (id: string) => {
    if (stopRequest.current) return;
    const controller = new AbortController();
    stopRequest.current = controller;
    onStopTarget(id);
    void run(async () => {
      const deadline = setTimeout(() => controller.abort(), stopRequestTimeoutMs);
      try {
        return await api<Session>(`/tracking/sessions/${id}/stop`, {
          method: "POST",
          signal: controller.signal,
        });
      } catch (failure) {
        const observed = current.current;
        if (controller.signal.reason === "confirmed" && observed?.id === id && !active(observed))
          return observed;
        const detail = failure instanceof ApiError ? ` ${failure.message}` : "";
        throw new Error(t("Tracking stop was not confirmed.") + detail);
      } finally {
        clearTimeout(deadline);
        if (stopRequest.current === controller) stopRequest.current = null;
      }
    });
  };
  const terminal = !!session && ["failed", "stopped", "interrupted"].includes(session.status);
  const feedback = (stopping && terminal ? "" : error) || pollError ||
    (stopping && session && !terminal && !busy ? t("Tracking stop was not confirmed.") : "");
  if (!overview?.enabled)
    return (
      <section class="panel">
        <button class="button secondary" onClick={onCamera}>
          {t("Camera")}
        </button>
        <h2>{t("Target tracking")}</h2>
        <small>{t("Experimental · identity unverified")}</small>
        <p role="status">
          {feedback ||
            t(
              overview
                ? "Tracking is disabled on this host. Enable the original SAM/Cutie worker; no substitute is used."
                : "Loading tracking status…",
            )}
        </p>
      </section>
    );
  expectedSource.current = session ? `${session.id}:${session.anchor.image_sha}` : "";
  expectedPreview.current = session
    ? `${session.id}:${session.revision}:${candidate}:${session.preview?.candidates[candidate]?.mask_sha ?? ""}`
    : "";
  const selecting = !!session && ["selecting", "preview_ready"].includes(session.status);
  const promptWorkspace = selecting || session?.status === "preview_pending";
  const canPreview =
    selecting && !busy && !stopping && sourceReady === expectedSource.current && (!!box || points.length > 0);
  const anchorCamera = session?.anchor.provenance;
  const camera = robot.state?.camera;
  const cameraMatchesPreview =
    robot.online &&
    camera?.available &&
    camera.fresh &&
    !!anchorCamera?.camera_id &&
    !!anchorCamera.session_id &&
    camera.provenance?.camera_id === anchorCamera.camera_id &&
    camera.provenance.session_id === anchorCamera.session_id;
  const canApprove =
    !busy &&
    !stopping &&
    session?.status === "preview_ready" &&
    cameraMatchesPreview &&
    !promptDirty &&
    sourceReady === expectedSource.current &&
    previewReady === expectedPreview.current;
  const showLive = choosingNewTarget || !session;
  const startupFailure = overview.worker?.startup_failure;
  const chooseNewTarget = () => {
    setLiveFrame("");
    setError("");
    setChoosingNewTarget(true);
  };
  const editBox = (value: number[] | null) => {
    setBox(value);
    setPromptDirty(true);
  };
  const requestPreview = (target: Session) =>
    void run(async () => {
      const updated = await post<Session>(`/tracking/sessions/${target.id}/prompts`, {
        revision: target.revision,
        points,
        labels,
        box,
      });
      setPromptDirty(false);
      return updated;
    });
  const approvePreview = (target: Session) =>
    void run(() =>
      post<Session>(`/tracking/sessions/${target.id}/start`, {
        revision: target.revision,
        candidate,
      }),
    );
  // Closing a session increments the backend's publication guard. The previous
  // generation remains eligible for read-only display of published evidence.
  const displayGeneration =
    session && terminal && session.latest?.generation === session.generation - 1
      ? session.latest.generation
      : (session?.generation ?? 0);
  return (
    <WorkspaceShell
      kind="tracking"
      camera={
        <>
          {session && terminal && (
            <TrackingSessionNotice
              session={session}
              workerReady={!!overview.worker?.alive}
              onNewTarget={showLive ? undefined : chooseNewTarget}
            />
          )}
          <div class="tracking-camera-content">
            {showLive ? (
              <div class="tracking-live-source">
                {robot.image ? (
                  <img
                    src={robot.image.url}
                    alt={t("Robot camera view")}
                    onLoad={(event) => {
                      const image = robot.image;
                      if (image && event.currentTarget.currentSrc === image.url) {
                        robot.imageLoaded(image.id);
                        if (robot.displayed.current === image.id) setLiveFrame(image.id);
                      }
                    }}
                    onError={() => {
                      setLiveFrame("");
                      if (robot.image) robot.imageFailed(robot.image.id);
                    }}
                  />
                ) : (
                  <div class="tracking-live-placeholder" role="status">
                    {robot.online ? t("Waiting for camera…") : t("Camera disconnected")}
                  </div>
                )}
                <div class="tracking-live-actions">
                  {robot.image && (
                    <span>
                      {cameraReady
                        ? t("Live camera · select a target to begin")
                        : t("Wait for a fresh displayed image.")}
                    </span>
                  )}
                  <button
                    class="button primary"
                    disabled={busy || !overview.worker?.alive || !cameraReady || robot.armed}
                    onClick={pin}
                  >
                    <ScanEye size={17} />
                    {t("Select target")}
                  </button>
                </div>
              </div>
            ) : session?.latest ? (
              <TrackingFrameView
                key={`${session.id}:${displayGeneration}`}
                frame={{
                  ...session.latest,
                  receivedAt: session.presentationTiming?.receivedAt ?? performance.now(),
                  requestMs: session.presentationTiming?.requestMs ?? 0,
                }}
                sessionId={session.id}
                generation={displayGeneration}
                enabled={!stopping && ["running", "start_pending"].includes(session.status)}
                terminal={terminal}
                status={session.status}
                maxAgeS={session.temporal_contract.max_result_age_s}
                options={annotations}
              />
            ) : session?.anchor ? (
              <TrackingSelection
                session={session}
                points={points}
                labels={labels}
                box={box}
                tool={tool}
                enabled={selecting && !busy && !stopping}
                candidate={candidate}
                sourceKey={`${session.id}:${session.anchor.image_sha}`}
                maskKey={`${session.id}:${session.revision}:${candidate}:${session.preview?.candidates[candidate]?.mask_sha ?? ""}`}
                actions={
                  promptWorkspace && (
                    <>
                      {session.status === "preview_ready" && !cameraMatchesPreview && (
                        <span class="tracking-selection-notice" role="status">
                          {t("Tracking requires a fresh frame from the selected camera session.")}
                        </span>
                      )}
                      <button
                        class={`button ${canApprove ? "secondary" : "primary"}`}
                        disabled={!canPreview}
                        onClick={() => requestPreview(session)}
                      >
                        {t("Preview model mask")}
                      </button>
                      <button
                        class="button primary"
                        disabled={!canApprove}
                        onClick={() => approvePreview(session)}
                      >
                        {t("Track this object")}
                      </button>
                    </>
                  )
                }
                onSourceReady={(key) => {
                  if (expectedSource.current === key) setSourceReady(key);
                }}
                onMaskReady={(key) => {
                  if (expectedPreview.current === key) setPreviewReady(key);
                }}
                onPoints={(p, l) => {
                  setPoints(p);
                  setLabels(l);
                  setPromptDirty(true);
                }}
                onBox={editBox}
                onError={(message) => {
                  setError(message);
                  setSourceReady("");
                  setPreviewReady("");
                }}
              />
            ) : null}
          </div>
        </>
      }
    >
      <section class="tracking-task" aria-label={t("Interactive target tracking")}>
        <div class="tracking-task-actions">
          <button class="button secondary" onClick={onCamera}>
            {t("Camera")}
          </button>
          {session && active(session) && (
            <button
              class="button secondary"
              disabled={stopping && busy}
              onClick={() => stopTracking(session.id)}
            >
              <Square size={16} />
              {t(stopping && busy ? "Stopping tracking…" : "Stop tracking")}
            </button>
          )}
        </div>
        <div class="section-title">
          <div>
            <span class="eyebrow">SAM 2.1 / CUTIE · {overview.device.toUpperCase()}</span>
            <h2>{t("Target tracking")}</h2>
            {!overview.worker?.alive && !startupFailure && (
              <span role="status" class="badge amber">
                {t("Tracking worker unavailable")}
              </span>
            )}
            <small>{t("Experimental · identity unverified")}</small>
          </div>
        </div>
        {feedback && (
          <p role="alert" class="banner">
            {feedback}
          </p>
        )}
        {startupFailure && (
          <p role="alert" class="banner">
            <code>{startupFailure.code}</code>
            <br />
            {startupFailure.message}
          </p>
        )}
        {(!session || !active(session)) && (
          <small>{t("Stationary observation only. No robot motion is requested.")}</small>
        )}
        {session && (
          <>
            <div class="tracking-status">
              <strong>
                {t("Session")}:{" "}
                {session.status === "running" && session.stream?.phase === "handoff"
                  ? t("Initializing")
                  : session.status === "running" && session.stream?.phase === "bootstrap"
                    ? t("Catching up to live video")
                    : session.status}
              </strong>
            </div>
            {promptWorkspace && (
              <TrackingPromptTools
                box={box}
                tool={tool}
                enabled={selecting && !busy && !stopping}
                preview={session.preview}
                candidate={candidate}
                onTool={setTool}
                onBox={editBox}
                onReset={() => {
                  setPoints([]);
                  setLabels([]);
                  editBox(null);
                }}
                onCandidate={setCandidate}
              />
            )}
            {!showLive && session.latest && (
              <div class="tracking-annotation-tools" aria-label={t("Tracking annotations")}>
                {(
                  [
                    ["mask", "Mask fill"],
                    ["outline", "Outline"],
                    ["box", "Box"],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    class="button secondary"
                    aria-pressed={annotations[key]}
                    onClick={() => setAnnotations({ ...annotations, [key]: !annotations[key] })}
                  >
                    {t(label)}
                  </button>
                ))}
                <small>{t("Extent from model mask · label from selected session")}</small>
              </div>
            )}
            <button
              class="button secondary"
              onClick={() =>
                void saveJSON(session, `tracking-${session.id}.json`).catch(showExportError)
              }
            >
              {t("Export tracking evidence")}
            </button>
            <details class="tracking-method">
              <DisclosureSummary>{t("Method and execution details")}</DisclosureSummary>
              <small>
                {session.dropped_frames} {t("producer frames dropped")}
              </small>
              <p class="muted">
                {t(
                  "Select an object on a frozen camera image. Original SAM creates the mask; original Cutie processes future frames. Tracking does not confirm physical identity.",
                )}
              </p>

              <p class="quality-note">
                {t(
                  "Experimental: full 5 FPS and held-out identity quality are not qualified. Visual tracking does not make the robot follow the target.",
                )}
              </p>
              <p class="muted" data-tracking-profile={overview.profile_version}>
                {t(
                  overview.profile_version === 3
                    ? "Profile 3 · experimental direct handoff · quality unqualified"
                    : "Profile 2 · bounded bootstrap before latest-frame tracking",
                )}
              </p>
              {session.stream && (
                <p class="muted" data-tracking-phase={session.stream.phase}>
                  {t("Scheduling")}: {session.stream.phase} · {session.stream.pending}{" "}
                  {t("pending source frames")} · {session.stream.pending_replacements}{" "}
                  {t("pending frames replaced")} · {session.stream.skipped_frames}{" "}
                  {t("admitted frames skipped")}
                </p>
              )}

              <p>
                {t(
                  session.profile_version === 3
                    ? "Original SAM 2.1 tiny and original Cutie base-mega. Custom experimental scheduling seeds the approved original image and mask, then infers on the newest image within the explicit initial gap. One replaceable pending model input is maintained from selection onward. Sampling quality and identity remain unqualified; no automatic reselection."
                    : "Original SAM 2.1 tiny and original Cutie base-mega. Custom scheduling uses bounded bootstrap sampling, then one replaceable latest frame. Skipped frames and temporal gaps are recorded; identity and sampling quality remain unverified. Empty-mask and time-gap rules are custom heuristics. A stale result does not establish the current location.",
                )}
              </p>
              <p>
                {t("Initial / steady capture gap")}:{" "}
                {session.temporal_contract?.initial_gap_s ?? "—"} /{" "}
                {session.temporal_contract?.steady_gap_s ?? "—"} s · {t("Result age limit")}:{" "}
                {session.temporal_contract?.max_result_age_s ?? "—"} s
              </p>
              <small>
                {t(
                  "Upstream mask quality scores are not identity probabilities. Missing models fail without substitute output.",
                )}
              </small>
            </details>
          </>
        )}
      </section>
    </WorkspaceShell>
  );
}
