import { saveJSON, showExportError } from "./download";
import { DisclosureSummary } from "./UIControls";
import { useEffect, useRef, useState } from "preact/hooks";
import { CirclePlus, CircleMinus, RectangleHorizontal, ScanEye, Square, X } from "lucide-preact";
import { api, evidence, post } from "./api";
import { t } from "./i18n";
import type { Robot } from "./useRobot";

import { WorkspaceShell } from "./WorkspaceShell";
import { TrackingFrameView } from "./TrackingFrameView";
import { TrackingSelection } from "./TrackingSelection";
import type { TrackingSession as Session, TrackingOverview as Overview } from "./trackingTypes";
import { trackingMaskUrl as maskUrl } from "./trackingTypes";
import type { AnnotationOptions } from "./trackingPair";
import "./tracking-presentation.css";
const active = (s: Session) =>
  ["selecting", "preview_pending", "preview_ready", "start_pending", "running"].includes(s.status);

export function TrackingConsole({ robot, onCamera }: { robot: Robot; onCamera: () => void }) {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [tool, setTool] = useState<"point" | "exclude" | "box">("point");
  const [points, setPoints] = useState<number[][]>([]);
  const [labels, setLabels] = useState<number[]>([]);
  const [box, setBox] = useState<number[] | null>(null);
  const [candidate, setCandidate] = useState(0);
  const [annotations, setAnnotations] = useState<AnnotationOptions>({
    mask: true,
    outline: true,
    box: true,
  });
  const [stopping, setStopping] = useState(false);
  const [promptDirty, setPromptDirty] = useState(false);
  const [sourceReady, setSourceReady] = useState("");
  const [previewReady, setPreviewReady] = useState("");
  const expectedPreview = useRef("");
  const expectedSource = useRef("");
  const epoch = useRef(0);
  const mutation = useRef(0);
  const current = useRef<Session | null>(null);
  current.current = session;

  useEffect(() => {
    let closed = false,
      loading = false;
    const load = async () => {
      if (loading || mutation.current) return;
      loading = true;
      const version = epoch.current;
      try {
        const result = await api<Overview>("/tracking");
        if (closed) return;
        setOverview(result);
        const id = current.current?.id || result.sessions[0]?.id;
        if (id) {
          const requested = performance.now();
          const s = await api<Session>(
            `/tracking/sessions/${id}?after=${current.current?.latest?.sequence ?? -1}`,
          );
          s.presentationTiming = {
            receivedAt: performance.now(),
            requestMs: performance.now() - requested,
          };
          if (!closed && epoch.current === version) {
            if (s.preview && current.current?.preview?.selected !== s.preview.selected)
              setCandidate(s.preview.selected);
            current.current = s;
            setSession(s);
          }
        }
      } catch (e) {
        if (!closed) setError((e as Error).message);
      } finally {
        loading = false;
      }
    };
    void load();
    const timer = setInterval(() => {
      if (!document.hidden && robot.online) void load();
    }, 250);
    return () => {
      closed = true;
      clearInterval(timer);
    };
  }, [robot.online]);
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
  const pin = () =>
    void run(async () => {
      const value = await post<Session>("/tracking/anchors", {
        frame_id: robot.displayed.current,
        request_key: crypto.randomUUID(),
      });
      setPoints([]);
      setLabels([]);
      setBox(null);
      setPromptDirty(false);
      setStopping(false);
      return value;
    });
  if (!overview?.enabled)
    return (
      <section class="panel">
        <button class="button secondary" onClick={onCamera}>
          {t("Camera")}
        </button>
        <h2>{t("Target tracking")}</h2>
        <small>{t("Experimental · identity unverified")}</small>
        <p role="status">
          {error ||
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
  return (
    <WorkspaceShell
      kind="tracking"
      camera={
        session?.latest ? (
          <TrackingFrameView
            key={`${session.id}:${session.generation}`}
            frame={{
              ...session.latest,
              receivedAt: session.presentationTiming?.receivedAt ?? performance.now(),
              requestMs: session.presentationTiming?.requestMs ?? 0,
            }}
            sessionId={session.id}
            generation={session.generation}
            enabled={!stopping && ["running", "start_pending"].includes(session.status)}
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
            enabled={selecting && !busy}
            candidate={candidate}
            sourceKey={`${session.id}:${session.anchor.image_sha}`}
            maskKey={`${session.id}:${session.revision}:${candidate}:${session.preview?.candidates[candidate]?.mask_sha ?? ""}`}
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
            onBox={(value) => {
              setBox(value);
              setPromptDirty(true);
            }}
            onError={(message) => {
              setError(message);
              setSourceReady("");
              setPreviewReady("");
            }}
          />
        ) : (
          <div class="tracking-live-source">
            <img
              src={robot.image?.url}
              alt={t("Robot camera view")}
              onLoad={() => {
                if (robot.image) robot.imageLoaded(robot.image.id);
              }}
              onError={robot.imageFailed}
            />
            <span>{t("Live camera · select a target to begin")}</span>
          </div>
        )
      }
    >
      <section class="tracking-task" aria-label={t("Interactive target tracking")}>
        <button class="button secondary tracking-back" onClick={onCamera}>
          {t("Camera")}
        </button>
        <div class="section-title">
          <div>
            <span class="eyebrow">SAM 2.1 / CUTIE · {overview.device.toUpperCase()}</span>
            <h2>{t("Target tracking")}</h2>
            {!overview.worker?.alive && (
              <span role="status" class="badge amber">
                {t("Tracking worker unavailable")}
              </span>
            )}
            <small>{t("Experimental · identity unverified")}</small>
          </div>
          {session && active(session) && (
            <button
              class="button secondary"
              onClick={() => {
                setStopping(true);
                void run(() => post(`/tracking/sessions/${session.id}/stop`));
              }}
            >
              <Square size={16} />
              {t("Stop tracking")}
            </button>
          )}
        </div>
        {error && (
          <p role="alert" class="banner">
            {error}
          </p>
        )}
        {(!session || !active(session)) && (
          <div class="tracking-actions">
            <button
              class="button primary"
              disabled={
                busy ||
                !overview.worker?.alive ||
                !robot.state?.camera.fresh ||
                robot.armed ||
                (!!session && active(session))
              }
              onClick={pin}
            >
              <ScanEye size={17} />
              {t("Select target")}
            </button>
            <small>{t("Stationary observation only. No robot motion is requested.")}</small>
          </div>
        )}
        {session && (
          <>
            <div class="tracking-status">
              <strong>
                {t("Session")}:{" "}
                {session.status === "running" && session.stream?.phase === "handoff"
                  ? t("Initializing")
                  : session.status}
              </strong>
              {session.error_code && <small role="alert">{session.error_code}</small>}
            </div>
            {session.anchor &&
              ["selecting", "preview_pending", "preview_ready"].includes(session.status) && (
                <>
                  <div class="tracking-tools">
                    {(
                      [
                        ["point", "Add point", CirclePlus],
                        ["exclude", "Exclude area", CircleMinus],
                        ["box", "Draw box", RectangleHorizontal],
                      ] as const
                    ).map(([id, name, Icon]) => (
                      <button
                        class="button secondary"
                        aria-pressed={tool === id}
                        disabled={!selecting || busy}
                        onClick={() => setTool(id)}
                      >
                        <Icon size={18} aria-hidden="true" />
                        {t(name)}
                      </button>
                    ))}
                    <button
                      class="button secondary"
                      disabled={!selecting || busy}
                      onClick={() => {
                        setPoints([]);
                        setLabels([]);
                        setBox(null);
                        setPromptDirty(true);
                      }}
                    >
                      <X size={16} />
                      {t("Reset prompt")}
                    </button>
                  </div>
                  <details>
                    <DisclosureSummary>{t("Keyboard box input")}</DisclosureSummary>
                    <div class="tracking-box-input">
                      {["Left", "Top", "Right", "Bottom"].map((name, i) => (
                        <label>
                          {t(name)}
                          <input
                            aria-label={t(`Target box ${name.toLowerCase()}`)}
                            disabled={!selecting || busy}
                            type="number"
                            min="0"
                            step="1"
                            value={box?.[i] ?? ""}
                            onInput={(e) => {
                              const next = box ? [...box] : [0, 0, 0, 0];
                              next[i] = Number(e.currentTarget.value);
                              setBox(next);
                              setPromptDirty(true);
                            }}
                          />
                        </label>
                      ))}
                    </div>
                  </details>
                  <button
                    class="button primary"
                    disabled={
                      busy ||
                      !selecting ||
                      sourceReady !== expectedSource.current ||
                      (!box && !points.length)
                    }
                    onClick={() =>
                      void run(() =>
                        post<Session>(`/tracking/sessions/${session.id}/prompts`, {
                          revision: session.revision,
                          points,
                          labels,
                          box,
                        }).then((value) => {
                          setPromptDirty(false);
                          return value;
                        }),
                      )
                    }
                  >
                    {t("Preview model mask")}
                  </button>
                  {session.preview && (
                    <div class="tracking-previews">
                      {session.preview.candidates.map((c, i) => (
                        <button
                          class={`tracking-preview ${candidate === i ? "selected" : ""}`}
                          aria-label={`${t("Mask candidate")} ${i + 1}`}
                          aria-pressed={candidate === i}
                          onClick={() => setCandidate(i)}
                        >
                          <img src={maskUrl(c.mask_sha)} alt={`${t("Actual SAM mask")} ${i + 1}`} />

                          <span>
                            {t("Model mask quality")}: {c.model_mask_quality_score.toFixed(3)}
                          </span>
                        </button>
                      ))}
                    </div>
                  )}
                  <button
                    class="button primary"
                    disabled={
                      busy ||
                      session.status !== "preview_ready" ||
                      promptDirty ||
                      sourceReady !== expectedSource.current ||
                      previewReady !== expectedPreview.current
                    }
                    onClick={() =>
                      void run(() =>
                        post(`/tracking/sessions/${session.id}/start`, {
                          revision: session.revision,
                          candidate,
                        }),
                      )
                    }
                  >
                    {t("Track this object")}
                  </button>
                </>
              )}
            {session.latest && (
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
