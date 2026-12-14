import { v4 as randomUUID } from "uuid";
import type { ComponentChildren } from "preact";
import { useEffect, useRef, useState } from "preact/hooks";
import {
  ArrowUpRight,
  Camera,
  Check,
  LoaderCircle,
  Maximize2,
  Minimize2,
  Route,
  Square,
  TriangleAlert,
} from "lucide-preact";
import { apiPath, api, post } from "../../shared/api";
import { t } from "../../shared/i18n";
import type { Robot } from "../drive/useRobot";
import { WorkspaceShell } from "../../app/WorkspaceShell";
import { DisclosureSummary } from "../../shared/UIControls";
import "./waypoints.css";

type Prediction = {
  waypoints: [number, number, number][];
  base_velocity?: [number, number, number];
  waypoint_dt_s?: number;
  stop?: boolean;
  visible?: boolean | null;
  raw_text?: string;
  server_latency_ms?: number;
  e2e_ms?: number;
  vision_encode_ms?: number;
  policy_forward_ms?: number;
};
type Probe = {
  id: string;
  instruction: string;
  frame_id: string;
  captured_at: string;
  source_mode: string;
  source_age_s: number;
  status: "running" | "completed" | "failed" | "cancelled";
  error: { code: string; message: string } | null;
  result: Prediction | null;
  roundtrip_ms: number | null;
  receivedAt?: number;
  ageBoundAtReceipt_s?: number;
};

function received(job: Probe, startedAt: number): Probe {
  const now = performance.now();
  return {
    ...job,
    receivedAt: now,
    ageBoundAtReceipt_s: job.source_age_s + (now - startedAt) / 1000,
  };
}
function ageBound(job: Probe, now: number): number {
  return (
    (job.ageBoundAtReceipt_s ?? job.source_age_s) +
    Math.max(0, now - (job.receivedAt ?? now)) / 1000
  );
}
type FollowState = {
  active: boolean;
  instruction: string;
  step: number;
  loop_limit?: number;
  last_command: [number, number];
  stop_flag: boolean;
  reason: string | null;
  error: { code: string; message: string } | null;
};
function followReadout(follow: FollowState | undefined, enabled: boolean) {
  if (follow?.active) {
    const [forward, turn] = follow.last_command;
    return `VLA ${follow.step}/${follow.loop_limit ?? "—"} · ${forward.toFixed(2)} / ${turn.toFixed(2)}`;
  }
  if (follow?.reason === "vla_loop_limit" || follow?.reason === "vla_target_limit")
    return t("VLA call limit reached");
  if (follow?.reason === "vla_time_limit") return t("VLA time limit reached");
  return enabled ? t("VLA closed-loop") : t("Prediction only");
}

type VendorFollowState = {
  active: boolean;
  target: "red" | "green" | "blue" | "apriltag" | null;
  error: string | null;
};
type Overview = {
  profile?: string;
  enabled: boolean;
  actuation_enabled?: boolean;
  tracking_available?: boolean;
  busy: boolean;
  latest: Probe | null;
  fault: { code: string; message: string } | null;
  follow?: FollowState;
  vendor_follow?: VendorFollowState;
};
type Backend = {
  ready: boolean;
  device?: string;
  model?: string;
  code?: string;
  message?: string;
  recorded_startup_attempt?: { utc: string; code: string; message?: string };
};

/** Snapshot pixels and derived output change as one source-bound presentation. */
function useProbePair(job: Probe | null) {
  const [pair, setPair] = useState<{ job: Probe; url: string } | null>(null);
  const latest = useRef(job);
  latest.current = job;
  const [error, setError] = useState("");
  useEffect(() => {
    setError("");
    if (!job) {
      setPair(null);
      return;
    }
    const id = job.id;
    const controller = new AbortController();
    let active = true,
      pending = "",
      committed = false;
    const deadline = setTimeout(() => {
      if (active) {
        active = false;
        controller.abort();
        setError(t("Input image deadline exceeded."));
      }
    }, 10000);
    void (async () => {
      try {
        const response = await fetch(apiPath(`/waypoints/${id}/image`), {
          signal: controller.signal,
        });
        if (!response.ok) throw new Error(t("Input image is unavailable."));
        pending = URL.createObjectURL(await response.blob());
        const image = new Image();
        image.src = pending;
        await image.decode();
        if (!active || latest.current?.id !== id) return;
        committed = true;
        setPair({ job: latest.current, url: pending });
      } catch (reason) {
        if (active) setError(String(reason));
      } finally {
        clearTimeout(deadline);
        if (!committed && pending) URL.revokeObjectURL(pending);
      }
    })();
    return () => {
      active = false;
      clearTimeout(deadline);
      controller.abort();
    };
  }, [job?.id]);
  useEffect(() => {
    if (job)
      setPair((old) =>
        old?.job.id === job.id
          ? {
              ...old,
              job: {
                ...job,
                ageBoundAtReceipt_s: Math.max(
                  ageBound(old.job, job.receivedAt ?? performance.now()),
                  job.ageBoundAtReceipt_s ?? job.source_age_s,
                ),
              },
            }
          : old,
      );
  }, [job]);
  useEffect(
    () => () => {
      if (pair) URL.revokeObjectURL(pair.url);
    },
    [pair?.url],
  );
  return { pair, error };
}

function Trajectory({ job, now }: { job: Probe; now: number }) {
  const result = job.result!;
  const points = result.waypoints;
  const range = Math.max(0.1, ...points.flatMap(([x, y]) => [Math.abs(x), Math.abs(y)]));
  const xy = ([x, y]: number[]) => [132 - (y / range) * 48, 68 - (x / range) * 48];
  return (
    <section class="waypoint-trajectory" aria-label={t("Predicted robot-local waypoints")}>
      <div class="waypoint-chart-title">
        <strong>{t("Robot-local path")}</strong>
        <span>{t("Prediction only")}</span>
      </div>
      <svg
        viewBox="0 0 264 136"
        role="img"
        aria-label={t("Predicted waypoints; forward is up and left is left")}
      >
        {[-1, -0.5, 0, 0.5, 1].map((n) => (
          <g key={n} class={n === 0 ? "path-axis" : "path-grid"}>
            <line x1={56} y1={68 + n * 48} x2={208} y2={68 + n * 48} />
            <line x1={132 + n * 48} y1={20} x2={132 + n * 48} y2={116} />
          </g>
        ))}
        <text x="132" y="14" text-anchor="middle">
          {t("Forward +x")}
        </text>
        <text x="12" y="72">
          {t("Left +y")}
        </text>
        <text x="252" y="128" text-anchor="end">
          ±{range.toFixed(2)} m
        </text>
        <polyline class="path-prediction" points={points.map((p) => xy(p).join(",")).join(" ")} />
        {points.map((p, i) => {
          const [x, y] = xy(p);
          return (
            <g key={i}>
              <title>{i + 1}</title>
              <circle class="path-point" cx={x} cy={y} r={i === points.length - 1 ? 4 : 2.5} />
              <line
                class="path-heading"
                x1={x}
                y1={y}
                x2={x - Math.sin(p[2]) * 7}
                y2={y - Math.cos(p[2]) * 7}
              />
            </g>
          );
        })}
        <path class="path-origin" d="M132 63 L128 73 L132 71 L136 73 Z" />
      </svg>
      <div class="waypoint-source-summary">
        <span>
          {t("Source")}: {job.frame_id.slice(-12)}
        </span>
        <span>
          {t("Input age upper bound")}: {ageBound(job, now).toFixed(1)} s
        </span>
      </div>
      <div class="waypoint-path-disclosures">
        <details class="waypoint-data">
          <DisclosureSummary>{t("Waypoint coordinates")}</DisclosureSummary>
          <div class="waypoint-overlay-sheet">
            <table>
              <thead>
                <tr>
                  <th>#</th>
                  <th>x · m</th>
                  <th>y · m</th>
                  <th>yaw · rad</th>
                </tr>
              </thead>
              <tbody>
                {points.map((p, i) => (
                  <tr>
                    <td>{i + 1}</td>
                    {p.map((n) => (
                      <td>{n.toFixed(3)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
        <details class="waypoint-data">
          <DisclosureSummary>{t("Run details")}</DisclosureSummary>
          <div class="waypoint-overlay-sheet">
            <div class="waypoint-timing">
              <span>
                {result.server_latency_ms === undefined ? t("Model step") : t("Server latency")}{" "}
                <strong>{(result.server_latency_ms ?? result.e2e_ms)?.toFixed(0) ?? "—"} ms</strong>
              </span>
              <span>
                {t("Host round trip")} <strong>{job.roundtrip_ms?.toFixed(0) ?? "—"} ms</strong>
              </span>
            </div>
            <p class="hint">
              {t("Submitted query")}: {job.instruction}
            </p>
            <p class="hint">
              {t("Source")}: {job.frame_id}
            </p>
            {result.base_velocity && (
              <p class="hint">
                {t("Proposed velocity, never executed")}:{" "}
                {result.base_velocity.map((n) => n.toFixed(2)).join(" / ")} m/s, m/s, rad/s
              </p>
            )}
            {result.waypoint_dt_s !== undefined && (
              <p class="hint">
                {t("Waypoint interval")}: {result.waypoint_dt_s} s · {t("Model stop")}:{" "}
                {result.stop ? t("Yes") : t("No")}
              </p>
            )}
            {result.raw_text && (
              <p class="hint">
                {t("Raw model output")}: <code>{result.raw_text}</code>
              </p>
            )}
          </div>
        </details>
      </div>
    </section>
  );
}

type ResultNotice = {
  jobId: string;
  frameId: string;
  generation: number;
};

export function WaypointConsole({
  robot,
  camera,
  onDrive,
}: {
  robot: Robot;
  camera: (actions: ComponentChildren) => ComponentChildren;
  onDrive: () => void;
}) {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [backend, setBackend] = useState<Backend | null>(null);
  const [instruction, setInstruction] = useState("");
  const [task, setTask] = useState<"vlnce" | "tracking">("vlnce");
  const taskRef = useRef<"vlnce" | "tracking">("vlnce");
  const [pane, setPane] = useState<"query" | "path" | "input">("query");
  const [expanded, setExpanded] = useState(false);
  const paneScroll = useRef<HTMLDivElement>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [pollError, setPollError] = useState("");
  const [clock, setClock] = useState(() => performance.now());
  const [resultNotice, setResultNotice] = useState<ResultNotice | null>(null);
  const mounted = useRef(true);
  const actionGeneration = useRef(0);
  const mutating = useRef(false);
  const activeId = useRef<string | null>(null);
  const followingRef = useRef(false);
  const vendorFollowingRef = useRef(false);
  const wakePoll = useRef<(() => void) | null>(null);
  const notifiedJobId = useRef<string | null>(null);
  const initializedPoll = useRef(false);
  const cancelledIds = useRef(new Set<string>());
  const job = overview?.latest || null;
  const reviewingInput = !expanded && pane === "input";
  const trackingAge = !expanded && (pane === "input" || (pane === "path" && !!job?.result));
  const { pair, error: imageError } = useProbePair(reviewingInput ? job : null);
  const current = pair && pair.job.id === job?.id ? pair : null;
  useEffect(() => {
    paneScroll.current?.scrollTo({ top: 0 });
  }, [pane, expanded]);
  useEffect(() => {
    if (!expanded) return;
    const close = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !event.defaultPrevented) setExpanded(false);
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [expanded]);
  useEffect(() => {
    if (!trackingAge) return;
    setClock(performance.now());
    const timer = setInterval(() => setClock(performance.now()), 500);
    return () => clearInterval(timer);
  }, [trackingAge, job?.id]);
  useEffect(() => {
    if (!resultNotice) return;
    const { jobId, generation } = resultNotice;
    const timer = setTimeout(() => {
      setResultNotice((old) =>
        old?.jobId === jobId && old.generation === generation ? null : old,
      );
    }, 6000);
    return () => clearTimeout(timer);
  }, [resultNotice]);
  useEffect(() => {
    if (
      !robot.online ||
      error ||
      pollError ||
      overview?.fault ||
      (job && job.status !== "completed")
    ) {
      setResultNotice(null);
    }
  }, [robot.online, error, pollError, overview?.fault, job?.id, job?.status]);
  useEffect(() => {
    mounted.current = true;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      const generation = actionGeneration.current;
      const startedAt = performance.now();
      const request = new AbortController();
      const abort = () => request.abort();
      controller.signal.addEventListener("abort", abort, { once: true });
      const deadline = setTimeout(abort, 12000);
      try {
        const [state, health] = await Promise.all([
          api<Overview>("/waypoints", { signal: request.signal }),
          api<Backend>(`/waypoints/backend?task=${taskRef.current}`, { signal: request.signal }),
        ]);
        if (!mounted.current || mutating.current || generation !== actionGeneration.current) return;
        const latest = state.latest ? received(state.latest, startedAt) : null;
        if (latest && cancelledIds.current.has(latest.id) && latest.status === "running") {
          setBackend(health);
          setPollError("");
          return;
        }
        if (!initializedPoll.current) {
          initializedPoll.current = true;
          if (latest && latest.status !== "running") notifiedJobId.current = latest.id;
        } else if (
          latest?.status === "completed" &&
          latest.result &&
          notifiedJobId.current !== latest.id &&
          !cancelledIds.current.has(latest.id)
        ) {
          notifiedJobId.current = latest.id;
          setResultNotice({ jobId: latest.id, frameId: latest.frame_id, generation });
        }
        setOverview({ ...state, latest });
        setBackend(health);
        setPollError("");
        activeId.current = latest?.status === "running" ? latest.id : null;
        followingRef.current = !!state.follow?.active;
        vendorFollowingRef.current = !!state.vendor_follow?.active;
      } catch (reason) {
        if (!controller.signal.aborted && !request.signal.aborted) {
          setPollError(String(reason));
        }
      } finally {
        clearTimeout(deadline);
        controller.signal.removeEventListener("abort", abort);
        if (mounted.current) timer = setTimeout(poll, followingRef.current ? 200 : 1250);
      }
    };
    wakePoll.current = () => {
      clearTimeout(timer);
      void poll();
    };
    void poll();
    return () => {
      mounted.current = false;
      wakePoll.current = null;
      controller.abort();
      clearTimeout(timer);
      if (activeId.current) void post(`/waypoints/${activeId.current}/cancel`).catch(() => {});
      if (followingRef.current) void post("/waypoints/follow/stop").catch(() => {});
      if (vendorFollowingRef.current) void post("/waypoints/vendor-follow/stop").catch(() => {});
    };
  }, []);
  async function startFollow() {
    if (submitting || !instruction.trim()) return;
    setSubmitting(true);
    setError("");
    try {
      const follow = await post<FollowState>("/waypoints/follow", { instruction, task });
      followingRef.current = follow.active;
      setOverview((old) => (old ? { ...old, follow } : old));
      setPane("path");
      wakePoll.current?.();
    } catch (reason) {
      setError(String(reason));
    } finally {
      setSubmitting(false);
    }
  }
  async function stopFollow() {
    setSubmitting(true);
    try {
      const follow = await post<FollowState>("/waypoints/follow/stop");
      followingRef.current = follow.active;
      setOverview((old) => (old ? { ...old, follow } : old));
    } catch (reason) {
      setError(String(reason));
    } finally {
      setSubmitting(false);
    }
  }
  async function startVendorFollow(target: "red" | "green" | "blue" | "apriltag") {
    if (submitting) return;
    setSubmitting(true);
    setError("");
    try {
      const vendor_follow = await post<VendorFollowState>("/waypoints/vendor-follow", { target });
      vendorFollowingRef.current = vendor_follow.active;
      setOverview((old) => (old ? { ...old, vendor_follow } : old));
    } catch (reason) {
      setError(String(reason));
    } finally {
      setSubmitting(false);
    }
  }
  async function stopVendorFollow() {
    setSubmitting(true);
    try {
      const vendor_follow = await post<VendorFollowState>("/waypoints/vendor-follow/stop");
      vendorFollowingRef.current = vendor_follow.active;
      setOverview((old) => (old ? { ...old, vendor_follow } : old));
    } catch (reason) {
      setError(String(reason));
    } finally {
      setSubmitting(false);
    }
  }
  async function run() {
    const frame = robot.paintedImage?.id;
    if (!frame || submitting) return;
    setSubmitting(true);
    mutating.current = true;
    const generation = ++actionGeneration.current;
    setError("");
    setResultNotice(null);
    const startedAt = performance.now();
    try {
      const created = await post<Probe>("/waypoints", {
        frame_id: frame,
        instruction,
        request_key: randomUUID(),
        task,
      });
      if (!mounted.current) {
        void post(`/waypoints/${created.id}/cancel`).catch(() => {});
        return;
      }
      const next = received(created, startedAt);
      activeId.current = next.status === "running" ? next.id : null;
      if (next.status === "completed" && next.result) {
        notifiedJobId.current = next.id;
        setResultNotice({ jobId: next.id, frameId: next.frame_id, generation });
      }
      setOverview((old) => ({
        enabled: true,
        fault: null,
        ...old,
        busy: next.status === "running",
        latest: next,
      }));
      if (!expanded) setPane("path");
    } catch (reason) {
      if (mounted.current) setError(String(reason));
    } finally {
      mutating.current = false;
      ++actionGeneration.current;
      if (mounted.current) setSubmitting(false);
    }
  }
  async function cancel() {
    if (!job || job.status !== "running") return;
    const id = job.id;
    cancelledIds.current.add(id);
    mutating.current = true;
    ++actionGeneration.current;
    setResultNotice(null);
    const startedAt = performance.now();
    try {
      const cancelled = await post<Probe>(`/waypoints/${id}/cancel`);
      if (mounted.current)
        setOverview((old) => (old ? { ...old, latest: received(cancelled, startedAt) } : old));
      activeId.current = null;
    } catch (reason) {
      if (mounted.current) setError(String(reason));
    } finally {
      mutating.current = false;
      ++actionGeneration.current;
    }
  }
  const issue =
    error ||
    pollError ||
    overview?.follow?.error?.message ||
    job?.error?.message ||
    overview?.fault?.message;
  const running = job?.status === "running";
  const canRun =
    !!backend?.ready &&
    !!overview?.enabled &&
    !overview.busy &&
    !overview.fault &&
    !submitting &&
    !!instruction.trim() &&
    robot.online &&
    robot.displayedFresh &&
    !robot.armed;
  const startup = backend?.recorded_startup_attempt;
  const lightNav = overview?.profile === "lightnav05_manual_query_snapshot_v1";
  const activeNotice =
    resultNotice &&
    job?.id === resultNotice.jobId &&
    job.status === "completed" &&
    !!job.result &&
    !issue &&
    robot.online
      ? resultNotice
      : null;
  const state = submitting
    ? t("Capturing frame…")
    : running
      ? t("Running inference…")
      : issue
        ? job?.status === "cancelled"
          ? t("Capture cancelled")
          : t("Capture failed")
        : job?.result
          ? lightNav
            ? t("{count} waypoints ready", { count: job.result.waypoints.length })
            : t("8 waypoints ready")
          : t("Snapshot preview");
  return (
    <WorkspaceShell
      kind="waypoints"
      camera={
        <div class={`waypoint-camera-column ${expanded ? "is-expanded" : ""}`}>
          {camera(
            <button
              class="waypoint-expand"
              aria-label={expanded ? t("Exit expanded camera") : t("Expand camera")}
              aria-expanded={expanded}
              onClick={() => setExpanded(!expanded)}
            >
              {expanded ? <Minimize2 size={18} /> : <Maximize2 size={18} />}
            </button>,
          )}
          <div class="waypoint-capture-bar">
            <div class="waypoint-capture-meta">
              <span class="waypoint-capture-state" role="status">
                {running || submitting ? (
                  <LoaderCircle size={15} class="waypoint-spinner" aria-hidden="true" />
                ) : issue ? (
                  <TriangleAlert size={15} aria-hidden="true" />
                ) : job?.result ? (
                  <Check size={15} aria-hidden="true" />
                ) : (
                  <Route size={15} aria-hidden="true" />
                )}
                <span>{state}</span>
              </span>
              <span class="waypoint-mode-tag">
                {followReadout(overview?.follow, !!overview?.actuation_enabled)}
              </span>
            </div>
            {activeNotice && (
              <button
                class="button secondary waypoint-result-notice"
                data-job-id={activeNotice.jobId}
                onClick={() => {
                  if (job?.id !== activeNotice.jobId || job.status !== "completed" || !job.result)
                    return;
                  setExpanded(false);
                  setPane("path");
                  setResultNotice(null);
                }}
              >
                <Check size={15} />
                <span>
                  {t("Open result")} · #{activeNotice.frameId.slice(-5)}
                </span>
              </button>
            )}
            <div class="waypoint-capture-actions">
              {overview?.follow?.active ? (
                <button
                  class="button secondary waypoint-shutter"
                  disabled={submitting}
                  onClick={() => void stopFollow()}
                >
                  <Square size={16} />
                  {t("Stop VLA")}
                </button>
              ) : (
                <>
                  {running ? (
                    <button class="button secondary waypoint-shutter" onClick={() => void cancel()}>
                      <Square size={16} />
                      {t("Cancel publication")}
                    </button>
                  ) : (
                    <button
                      class="button primary waypoint-shutter"
                      disabled={!canRun}
                      onClick={() => void run()}
                    >
                      <Camera size={17} />
                      {t("Capture & run")}
                    </button>
                  )}
                  {overview?.actuation_enabled && (
                    <button
                      class="button primary"
                      disabled={!canRun || submitting}
                      onClick={() => void startFollow()}
                    >
                      <Route size={16} />
                      {t("Run VLA")}
                    </button>
                  )}
                </>
              )}
              {expanded && !activeNotice && (job?.result || issue) && (
                <button
                  class="button secondary"
                  onClick={() => {
                    setExpanded(false);
                    setPane("path");
                  }}
                >
                  {t("View result")}
                </button>
              )}
              {expanded && (
                <button
                  class="button secondary"
                  onClick={() => {
                    setExpanded(false);
                    setPane("query");
                  }}
                >
                  {t("Edit query")}
                </button>
              )}
              <button class="button secondary waypoint-drive-button" onClick={onDrive}>
                <ArrowUpRight size={15} />
                {t("Drive")}
              </button>
            </div>
          </div>
        </div>
      }
    >
      <div class="waypoint-pane-tabs" aria-label={t("Waypoint panels")}>
        <button aria-pressed={pane === "query"} onClick={() => setPane("query")}>
          {t("Query")}
        </button>
        <button aria-pressed={pane === "path"} onClick={() => setPane("path")}>
          {t("Path")}
        </button>
        <button disabled={!job} aria-pressed={pane === "input"} onClick={() => setPane("input")}>
          {t("Probe input")}
        </button>
      </div>
      <div class="waypoint-health-line">
        <span class={`waypoint-worker-state ${backend?.ready && !overview?.fault ? "ready" : ""}`}>
          {overview?.fault
            ? t("Worker restart required")
            : backend?.ready
              ? t("Worker ready")
              : t("Worker unavailable")}
        </span>
        <code>
          {overview?.fault?.code ||
            (backend?.ready
              ? `${backend.model || backend.device} · ${task === "tracking" ? "tracking" : "vlnce"}`
              : startup
                ? `${t("Last startup")}: ${startup.code}`
                : backend?.code)}
        </code>
      </div>
      {overview?.tracking_available && (
        <div class="waypoint-pane-tabs" aria-label={t("Model task")}>
          <button
            aria-pressed={task === "vlnce"}
            disabled={!!overview?.follow?.active}
            onClick={() => {
              taskRef.current = "vlnce";
              setTask("vlnce");
              wakePoll.current?.();
            }}
          >
            {t("Navigation (vlnce)")}
          </button>
          <button
            aria-pressed={task === "tracking"}
            disabled={!!overview?.follow?.active}
            onClick={() => {
              taskRef.current = "tracking";
              setTask("tracking");
              wakePoll.current?.();
            }}
          >
            {t("Tracking (follow)")}
          </button>
        </div>
      )}
      {overview?.actuation_enabled && (
        <div class="waypoint-pane-tabs" aria-label={t("Kit follow demos")}>
          {overview?.vendor_follow?.active ? (
            <button
              class="button secondary"
              disabled={submitting}
              onClick={() => void stopVendorFollow()}
            >
              <Square size={14} />
              {t(`Stop kit (${overview.vendor_follow.target})`)}
            </button>
          ) : (
            <>
              {(["red", "green", "blue", "apriltag"] as const).map((target) => (
                <button
                  key={target}
                  disabled={submitting || !!overview?.follow?.active}
                  onClick={() => void startVendorFollow(target)}
                >
                  {target === "apriltag" ? t("Kit: AprilTag") : t(`Kit: ${target}`)}
                </button>
              ))}
            </>
          )}
        </div>
      )}
      <div class="waypoint-pane-scroll" ref={paneScroll} key={pane}>
        {issue && (
          <div class="waypoint-error" role="alert">
            <code>{job?.error?.code || overview?.fault?.code}</code>
            <p>{issue}</p>
          </div>
        )}
        {pane === "query" ? (
          <>
            <label class="waypoint-query-label" for="waypoint-instruction">
              {t("Target instruction")}
            </label>
            <textarea
              id="waypoint-instruction"
              rows={2}
              maxLength={2000}
              value={instruction}
              disabled={overview?.busy || submitting}
              placeholder={t("For example: Follow the person wearing a red jacket.")}
              onInput={(e) => setInstruction(e.currentTarget.value)}
            />
            <p class="hint">
              {lightNav
                ? t("Capture one RGB frame for LightNav-0.5.")
                : t("Capture one frame for MiniCPM. DAM disabled.")}
            </p>
            {!backend?.ready && (
              <div class="waypoint-prerequisite" role="status">
                <div class="waypoint-prerequisite-head">
                  <strong>{t("Model worker required")}</strong>
                  {!lightNav && <code>make waypoint-worker</code>}
                </div>
                <p>{backend?.message || t("Checking the dedicated CUDA worker…")}</p>
                {startup && (
                  <details>
                    <DisclosureSummary>{t("Last recorded startup attempt")}</DisclosureSummary>
                    <div class="waypoint-overlay-sheet">
                      <code>{startup.code}</code>
                      <p>{startup.message}</p>
                      <time>{startup.utc}</time>
                    </div>
                  </details>
                )}
              </div>
            )}
            {robot.armed && (
              <p role="status">{t("Disarm manual controls before capturing a probe.")}</p>
            )}
          </>
        ) : pane === "input" ? (
          current ? (
            <figure class="waypoint-input">
              <div class="waypoint-input-heading">
                <span>{t("Frozen inference input")}</span>
                <span>{current.job.source_mode}</span>
              </div>
              <img src={current.url} alt={t("Exact waypoint inference input")} />
              <figcaption>
                <span>{current.job.frame_id}</span>
                <span>
                  {t("Input age upper bound")}: {ageBound(current.job, clock).toFixed(1)} s
                </span>
              </figcaption>
            </figure>
          ) : (
            <p
              class={imageError ? "waypoint-error" : "hint"}
              role={imageError ? "alert" : "status"}
            >
              {imageError || t("Loading captured frame…")}
            </p>
          )
        ) : job?.result ? (
          <Trajectory job={job} now={clock} />
        ) : (
          <p class="hint">
            {running || overview?.follow?.active ? t("Waiting for the predicted path…") : t("No model path yet")}
          </p>
        )}
      </div>
    </WorkspaceShell>
  );
}
