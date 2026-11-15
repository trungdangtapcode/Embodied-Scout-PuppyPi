import { saveURL, showExportError } from "./download";
import { Select, DisclosureSummary, Checkbox } from "./UIControls";
import { render, type ComponentChildren } from "preact";
import { useEffect, useRef, useState } from "preact/hooks";
import {
  Activity,
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  ArrowUpRight,
  Camera,
  Check,
  ChevronRight,
  CircleStop,
  ClipboardCheck,
  Download,
  Fingerprint,
  FolderOpen,
  History as HistoryIcon,
  Layers,
  LoaderCircle,
  LockKeyhole,
  LogOut,
  Plus,
  Radio,
  RefreshCw,
  ScanLine,
  ShieldCheck,
  SlidersHorizontal,
  Square,
  Upload,
  Wifi,
  WifiOff,
  X,
} from "lucide-preact";
import "@fontsource/manrope/latin-400.css";
import "@fontsource/manrope/latin-500.css";
import "@fontsource/manrope/latin-600.css";
import "@fontsource/manrope/latin-700.css";
import "@fontsource/manrope/vietnamese-400.css";
import "@fontsource/manrope/vietnamese-500.css";
import "@fontsource/manrope/vietnamese-600.css";
import "@fontsource/manrope/vietnamese-700.css";
import "@fontsource/barlow-condensed/latin-600.css";
import "@fontsource/barlow-condensed/latin-700.css";
import "@fontsource/barlow-condensed/vietnamese-600.css";
import "@fontsource/barlow-condensed/vietnamese-700.css";
import "./style.css";
import "./field-console.css";
import { t, getLocale, setLocale, type Locale } from "./i18n";
import { api, evidence, post, timeOf, when } from "./api";
import type { Checklist, History, ObjectRecord, Report } from "./types";
import { type Robot, useRobot } from "./useRobot";
import { RoomConsole } from "./RoomConsole";
import { SearchConsole } from "./SearchConsole";
import { TrackingConsole } from "./TrackingConsole";
import { ImplementationInfo } from "./ImplementationInfo";
import { DrivePad } from "./DrivePad";
import { DriveStatus, DriveFailure, driveFeedback } from "./DriveStatus";
import { CameraTools, type Snapshot } from "./ConsoleTools";
import { TelemetryConsole } from "./TelemetryConsole";
import { ReplayConsole } from "./ReplayConsole";
import { PhoneObserver } from "./PhoneObserver";
import { VisionConsole } from "./VisionConsole";
import { EnrollmentConsole, type AppendTarget } from "./EnrollmentConsole";
import "./mission-console.css";
import "./controls.css";
import "./teleoperation.css";
import "./native-console.css";
import { WorkspaceShell } from "./WorkspaceShell";
import { WaypointConsole } from "./WaypointConsole";
import { useConsoleNavigation, type Tab } from "./useConsoleNavigation";
import { useNativeNavigation } from "./useNativeNavigation";

const getNavigation = () =>
  [
    { id: "control", label: t("Drive"), icon: SlidersHorizontal, subtitle: t("Manual movement") },
    {
      id: "monitor",
      label: t("Observe"),
      icon: ScanLine,
      subtitle: t("Select, track and inspect camera evidence"),
    },
    {
      id: "inspect",
      label: t("Missions"),
      icon: ClipboardCheck,
      subtitle: t("Supported tasks and explicit prerequisites"),
    },
    {
      id: "library",
      label: t("Memory"),
      icon: Layers,
      subtitle: t("Reference images and recorded observations"),
    },
    {
      id: "replay",
      label: t("Replay"),
      icon: HistoryIcon,
      subtitle: t("Recorded frames and accepted commands"),
    },
  ] as const;
function label(key: string) {
  const labels: Record<string, string> = {
    pass: t("Pass"),
    fail: t("Needs review"),
    unknown: t("Unknown"),
    present: t("Present"),
    absent: t("Absent"),
    correct_location: t("Correct location"),
    missing: t("Missing object"),
    wrong_location: t("Wrong location"),
    no_fresh_evidence: t("No fresh evidence"),
    insufficient_visibility: t("Limited visibility"),
    uncertain_evidence: t("Uncertain evidence"),
    archived_object: t("Archived object"),
    present_at_expected_station: t("Correct location"),
    misplaced: t("Wrong location"),
    insufficient_or_conflicting_view: t("Unclear or conflicting view"),
    console_ready: t("Console ready"),
    camera_connected: t("Camera connected"),
    camera_disconnected: t("Camera disconnected"),
    control_armed: t("Control armed"),
    control_stopped: t("Control disarmed"),
    demo_loaded: t("Demo loaded"),
    observation_saved: t("Evidence saved"),
    object_taught: t("Object taught"),
    inspection_completed: t("Assessment completed"),
  };
  return labels[key] || key.replaceAll("_", " ");
}

function Badge({ children, tone = "" }: { children: ComponentChildren; tone?: string }) {
  return <span class={`badge ${tone}`}>{children}</span>;
}
function Empty({ title, children }: { title: string; children: ComponentChildren }) {
  return (
    <div class="empty">
      <ScanLine size={32} />
      <h3>{title}</h3>
      <p>{children}</p>
    </div>
  );
}
function Modal({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ComponentChildren;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    ref.current?.showModal();
    return () => {
      mounted.current = false;
      ref.current?.close();
    };
  }, []);
  return (
    <dialog
      ref={ref}
      onClose={() => {
        if (mounted.current) onClose();
      }}
      aria-label={title}
    >
      <div class="modal-head">
        <h2>{title}</h2>
        <button class="icon-button" onClick={() => ref.current?.close()} aria-label={t("Close")}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
function CameraView({
  robot,
  compact = false,
  driving = false,
  onDiagnostics,
  cameraAction,
}: {
  robot: Robot;
  compact?: boolean;
  driving?: boolean;
  onDiagnostics?: () => void;
  cameraAction?: ComponentChildren;
}) {
  const { state, online, image, paintedImage } = robot;
  const live = online && state?.camera.available;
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
          {driving ? t(driveFeedback(robot)) : cameraAction ? t("Live camera") : "ROBOT VIEW"}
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
                ? t("Robot relay · RGB")
                : t("Source unavailable")}
        </span>
        {cameraAction}
      </div>
      {driving && <DriveFailure robot={robot} />}
      <div class="camera-image">
        {image ? (
          <img
            src={image.url}
            alt={t("Robot camera view")}
            onLoad={() => {
              robot.imageLoaded(image.id);
              requestAnimationFrame(() =>
                requestAnimationFrame(() => {
                  if (robot.displayed.current !== image.id) return;
                  robot.imagePainted(image.id);
                  window.dispatchEvent(
                    new CustomEvent("puppypi-camera-painted", {
                      detail: {
                        frame_id: image.id,
                        captured_at: image.capturedAt,
                        painted_client_unix_ms: performance.timeOrigin + performance.now(),
                      },
                    }),
                  );
                }),
              );
            }}
            onError={robot.imageFailed}
          />
        ) : (
          <div class="camera-empty">
            <Camera size={40} />
            <p>{online ? t("Waiting for camera\u2026") : t("Camera disconnected")}</p>
          </div>
        )}

        <div class="camera-caption">
          <span>
            <Camera size={16} /> {live ? t("Front view") : image ? t("Last image · connection interrupted") : t("No live image")}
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
        <DriveStatus robot={robot} onDiagnostics={onDiagnostics} />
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

function LanguagePicker({ value, onChange }: { value: Locale; onChange: (value: Locale) => void }) {
  return (
    <Select
      class="language-picker"
      aria-label={t("Language")}
      value={value}
      onChange={(event) => onChange(event.currentTarget.value === "vi" ? "vi" : "en")}
    >
      <option value="en">English</option>
      <option value="vi">VI</option>
    </Select>
  );
}

function App() {
  const [locale, updateLocale] = useState<Locale>(getLocale);
  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);
  const [auth, setAuth] = useState<"loading" | "paired" | "unpaired">("loading");
  const [token, setToken] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const {
    tab,
    setTab,
    monitorView,
    setMonitorView,
    memoryView,
    setMemoryView,
    missionView,
    setMissionView,
    modal,
    setModal,
    selected,
    setSelected,
    registration,
    setRegistration,
    backDestination,
  } = useConsoleNavigation();
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [objects, setObjects] = useState<ObjectRecord[]>([]);
  const [checklists, setChecklists] = useState<Checklist[]>([]);
  const [reports, setReports] = useState<Report[]>([]);
  const [history, setHistory] = useState<History | null>(null);
  const robot = useRobot(auth === "paired", setNotice, () => {
    setAuth("unpaired");
    setNotice(t("Your session expired. Enter the host pairing code again."));
  });
  useEffect(() => {
    const lockLandscape = () => {
      const orientation = (screen as Screen & { orientation?: { lock?: (o: string) => Promise<void> } })
        .orientation;
      orientation?.lock?.("landscape")?.catch(() => {});
    };
    lockLandscape();
    window.addEventListener("pointerdown", lockLandscape, { once: true, passive: true });
    return () => window.removeEventListener("pointerdown", lockLandscape);
  }, []);
  const changeLanguage = (value: Locale) => {
    if (auth === "paired") robot.stop();
    setLocale(value);
    updateLocale(value);
    setNotice("");
  };
  const languagePicker = <LanguagePicker value={locale} onChange={changeLanguage} />;
  const refresh = async () => {
    const [o, c, r] = await Promise.all([
      api<ObjectRecord[]>("/objects"),
      api<Checklist[]>("/checklists"),
      api<Report[]>("/reports"),
    ]);
    setObjects(o);
    setChecklists(c);
    setReports(r);
  };
  const act = async (work: () => Promise<unknown>, success?: string) => {
    setBusy(true);
    setNotice("");
    try {
      await work();
      if (success) setNotice(success);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : t("Unable to complete the action."));
    } finally {
      setBusy(false);
    }
  };
  useEffect(() => {
    void api("/state")
      .then(() => setAuth("paired"))
      .catch(() => setAuth("unpaired"));
  }, []);
  useEffect(() => {
    if (auth === "paired") void refresh().catch((error) => setNotice(error.message));
  }, [auth]);
  const switchTab = (next: Tab) => {
    if (next !== tab && (robot.armed || tab === "control")) robot.stop();
    setTab(next);
  };
  const openMemoryCapture = (capture: Snapshot) => {
    robot.stop();
    setSnapshot(capture);
    setMemoryView("room");
    setTab("library");
  };
  const openRegistration = (
    capture: Snapshot | null = null,
    target: AppendTarget | null = null,
  ) => {
    robot.stop();
    ++historyGeneration.current;
    setSelected(null);
    setModal(null);
    setRegistration({ capture, target });
  };
  const openInspect = () => {
    setMissionView("checklists");
    switchTab("inspect");
  };
  const openHealth = () => {
    robot.stop();
    setModal("health");
  };
  const openObserve = (view: "live" | "track" | "detect" | "phone") => {
    robot.stop();
    setMonitorView(view);
  };
  const historyGeneration = useRef(0);
  const openHistory = async (obj: ObjectRecord) => {
    const generation = ++historyGeneration.current;
    setHistory(null);
    setSelected(obj);
    try {
      const value = await api<History>(`/objects/${obj.id}/history`);
      if (generation === historyGeneration.current) setHistory(value);
    } catch (error) {
      setNotice(String(error));
    }
  };
  useNativeNavigation(() => {
    robot.stop();
    if (auth !== "paired") return "exit";
    ++historyGeneration.current;
    const dialogs = [...document.querySelectorAll<HTMLDialogElement>("dialog[open]")];
    const top = dialogs.at(-1);
    if (top) {
      if (top.dispatchEvent(new Event("cancel", { cancelable: true })) && top.open) top.close();
      return "handled";
    }
    return backDestination();
  }, setNotice);
  const navigation = getNavigation();
  const selectedNav = navigation.find((n) => n.id === tab)!;

  if (auth !== "paired")
    return (
      <main class="pair-page field-mode native-pair">
        <header class="pair-app-header">
          <img src="/icon.svg" alt="" />
          <strong>SCOUT / PuppyPi</strong>
        </header>
        <section class="pair-form">
          <div class="pair-language">{languagePicker}</div>
          <Badge tone="green">
            <LockKeyhole size={14} />
            {t("Private host connection")}
          </Badge>
          <h2>{t("Pair with PuppyPi")}</h2>
          <p>
            {t("Enter the pairing code shown in the PuppyPi host terminal to open the console.")}
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void act(async () => {
                await post("/session", { token });
                setAuth("paired");
                setToken("");
              });
            }}
          >
            <label>
              {t("Pairing code")}
              <input
                autoComplete="off"
                type="password"
                value={token}
                onInput={(e) => setToken(e.currentTarget.value)}
                required
                placeholder={t("Enter the host code")}
              />
            </label>
            <button class="button primary wide" disabled={busy || auth === "loading"}>
              {auth === "loading" ? t("Connecting\u2026") : t("Open Field Console")}
              <ArrowUpRight size={18} />
            </button>
          </form>
          <p class="hint">
            {t(
              "Your phone must be able to reach the host. A new code is generated when the host starts.",
            )}
          </p>
          {notice && (
            <p role="alert" class="notice-inline">
              {notice}
            </p>
          )}
        </section>
      </main>
    );

  return (
    <div
      class={`shell mission-shell native-console field-mode${tab === "control" ? " control-mode" : ""}${tab === "monitor" ? " observe-mode" : ""}${tab === "inspect" && missionView === "search" ? " search-mode" : ""}`}
    >
      <aside class="sidebar">
        <a class="brand" href="/" aria-label="PuppyPi home">
          <img src="/icon.svg" alt="" />
          <span>
            PuppyPi<small>FIELD CONSOLE</small>
          </span>
        </a>
        <span class="nav-label">WORKSPACE</span>
        <nav aria-label={t("Main navigation")}>
          {navigation.map((n) => (
            <button
              key={n.id}
              class={tab === n.id ? "active" : ""}
              aria-label={n.label}
              onClick={() => switchTab(n.id)}
              aria-current={tab === n.id ? "page" : undefined}
            >
              <n.icon size={20} />
              <span>{n.label}</span>
              {tab === n.id && <ChevronRight class="nav-chevron" size={16} />}
            </button>
          ))}
        </nav>
        <div class="sidebar-bottom">
          <div class="robot-mark">
            <img src="/icon.svg" alt="" />
            <div>
              <strong>PuppyPi Standard</strong>
              <small>
                {robot.state?.mode === "synthetic"
                  ? "Synthetic workspace"
                  : robot.state?.mode === "simulation"
                    ? t("Gazebo simulation")
                    : "Selected robot relay"}
              </small>
            </div>
          </div>
          <button
            class="text-button"
            onClick={() =>
              void act(async () => {
                robot.stop();
                await api("/session", { method: "DELETE" });
                setAuth("unpaired");
              })
            }
          >
            <LogOut size={16} />
            {t("Sign out this device")}
          </button>
        </div>
      </aside>
      <div class="workspace">
        <header class="topbar">
          <div class="console-identity">
            <h1 class="instrument-title">{selectedNav.label}</h1>
          </div>
          {tab === "monitor" && monitorView !== "live" && monitorView !== "track" && (
            <div class="workspace-tabs" aria-label={t("Observe tools")}>
              {(
                [
                  ["live", "Camera"],
                  ["track", "Track target"],
                  ["detect", "Compare objects"],
                  ["phone", "Phone camera"],
                ] as const
              ).map(([id, name]) => (
                <button aria-pressed={monitorView === id} onClick={() => openObserve(id)}>
                  {t(name)}
                </button>
              ))}
            </div>
          )}
          {tab === "library" && (
            <div class="workspace-tabs" aria-label={t("Memory tools")}>
              <button
                aria-pressed={memoryView === "objects"}
                onClick={() => setMemoryView("objects")}
              >
                {t("Library")}
              </button>
              <button aria-pressed={memoryView === "room"} onClick={() => setMemoryView("room")}>
                {t("Room memory")}
              </button>
            </div>
          )}
          {tab === "inspect" && (
            <div class="workspace-tabs" aria-label={t("Mission tools")}>
              <button
                aria-pressed={missionView === "waypoints"}
                onClick={() => {
                  robot.stop();
                  setMissionView("waypoints");
                }}
              >
                {t("Waypoints")}
              </button>
              <button
                aria-pressed={missionView === "search"}
                onClick={() => setMissionView("search")}
              >
                {t("Station search")}
              </button>
              <button
                aria-pressed={missionView === "checklists"}
                onClick={() => setMissionView("checklists")}
              >
                {t("Checklists")}
              </button>
            </div>
          )}
          <div class="topbar-actions">
            <button
              class="source-button"
              aria-label={t("Source")}
              onClick={() => {
                robot.stop();
                setModal("source");
              }}
            >
              <ShieldCheck size={16} />
              <span>{t("Source")}</span>
            </button>
            <button
              class="source-button"
              aria-label={t("Health")}
              title={t("Health")}
              onClick={openHealth}
            >
              <Activity size={16} />
              <span>{t("Telemetry")}</span>
            </button>
            <button
              class="source-button"
              aria-label={t("Camera tools")}
              title={t("Camera tools")}
              onClick={() => {
                robot.stop();
                setModal("camera");
              }}
            >
              <Camera size={18} />
            </button>
            <button
              class="source-button"
              aria-label={t("Console settings")}
              title={t("Console settings")}
              onClick={() => {
                robot.stop();
                setModal("settings");
              }}
            >
              <SlidersHorizontal size={18} />
            </button>
            <span class={`connection ${robot.online ? "" : "offline"}`}>
              {robot.online ? <Wifi size={16} /> : <WifiOff size={16} />}
              <span>{robot.online ? "Host online" : t("Disconnected")}</span>
            </span>
            <button class="stop-button" onClick={robot.stop}>
              <CircleStop size={18} /> STOP
            </button>
          </div>
        </header>
        <main class="content" data-tab={tab}>
          {!robot.online && (
            <div class="banner">
              <WifiOff size={18} />
              {t("Host disconnected. Controls are locked; reconnecting.")}
            </div>
          )}
          {snapshot && (tab === "monitor" || tab === "control") && (
            <div class="capture-saved" role="status">
              <span>
                {t("Saved capture")}: {snapshot.frame_id}
              </span>
              <button onClick={() => openMemoryCapture(snapshot)}>
                {t("Use capture in memory")}
              </button>
              <button onClick={() => openRegistration(snapshot)}>
                {t("Register object from capture")}
              </button>
              <button aria-label={t("Dismiss capture")} onClick={() => setSnapshot(null)}>
                <X size={16} />
              </button>
            </div>
          )}
          {tab === "monitor" && monitorView === "track" && (
            <TrackingConsole robot={robot} onCamera={() => openObserve("live")} />
          )}
          {tab === "monitor" && monitorView === "detect" && <VisionConsole robot={robot} />}
          {tab === "monitor" && monitorView === "phone" && <PhoneObserver />}
          {tab === "replay" && (
            <ReplayConsole
              onMemory={openMemoryCapture}
              onRegister={(capture) => openRegistration(capture)}
            />
          )}
          {tab === "inspect" && missionView === "waypoints" && (
            <WaypointConsole
              robot={robot}
              camera={(action) => <CameraView robot={robot} compact cameraAction={action} />}
              onDrive={() => switchTab("control")}
            />
          )}
          {tab === "inspect" && missionView === "search" && (
            <WorkspaceShell kind="search" camera={<CameraView robot={robot} compact />}>
              <details class="mission-prerequisites">
                <DisclosureSummary>{t("Station search prerequisites")}</DisclosureSummary>
                <p>
                  {t(
                    "Requires the calibrated search-sim backend, registered references and the original model worker. Gazebo imagery is not qualified for this task. The supplied station graph is not a reconstructed room map.",
                  )}
                </p>
              </details>
              <SearchConsole objects={objects} />
            </WorkspaceShell>
          )}
          {tab === "library" && memoryView === "room" && (
            <WorkspaceShell kind="memory" camera={<CameraView robot={robot} compact />}>
              <RoomConsole
                robot={robot}
                objects={objects}
                onRefresh={refresh}
                snapshot={snapshot}
                onClearSnapshot={() => setSnapshot(null)}
              />
            </WorkspaceShell>
          )}
          {((tab === "monitor" && monitorView === "live") || tab === "control") && (
            <WorkspaceShell
              kind={tab === "control" ? "drive" : "observe"}
              camera={
                <CameraView robot={robot} driving={tab === "control"} onDiagnostics={openHealth} />
              }
            >
              {tab === "control" ? (
                <DrivePad robot={robot} />
              ) : (
                <>
                  {tab === "monitor" && monitorView === "live" && (
                    <div class="workspace-tabs" aria-label={t("Observe tools")}>
                      {(
                        [
                          ["live", "Camera"],
                          ["track", "Track target"],
                          ["detect", "Compare objects"],
                          ["phone", "Phone camera"],
                        ] as const
                      ).map(([id, name]) => (
                        <button aria-pressed={monitorView === id} onClick={() => openObserve(id)}>
                          {t(name)}
                        </button>
                      ))}
                    </div>
                  )}
                  <div class="observe-task-heading">
                    <h2>{t("Observe")}</h2>
                    <span class="badge">
                      {t(
                        robot.online && robot.displayedFresh
                          ? "Ready to observe"
                          : "Waiting for signal",
                      )}
                    </span>
                  </div>
                  <p class="muted">
                    {t("Freeze the displayed frame, select an object, then save a reference.")}
                  </p>
                  <button class="button primary wide" onClick={() => openRegistration()}>
                    <Camera size={18} />
                    {t("Register object")}
                  </button>
                  <CameraTools robot={robot} onSaved={setSnapshot} onError={setNotice} />
                  <button class="button secondary wide" onClick={() => switchTab("control")}>
                    {t("Open controls")}
                    <ArrowUpRight size={18} />
                  </button>
                  <button class="button secondary wide inspect-shortcut" onClick={openInspect}>
                    <ScanLine size={18} />
                    {t("Open Inspect")}
                  </button>
                  <details class="observation-details">
                    <DisclosureSummary>{t("Evidence notebook and activity")}</DisclosureSummary>
                    <div class="lower-grid">
                      <section class="panel">
                        <div class="section-title">
                          <h2>{t("Evidence notebook")}</h2>
                          <FolderOpen size={18} />
                        </div>
                        <div class="memory-count">
                          <strong>{objects.length}</strong>
                          <div>
                            {t("taught objects")}
                            <small>
                              {t("{reports} recent reports · {checklists} checklists", {
                                reports: reports.length,
                                checklists: checklists.length,
                              })}
                            </small>
                          </div>
                        </div>
                        <div class="reference-strip">
                          {objects.slice(0, 5).map((obj) => (
                            <button
                              key={obj.id}
                              onClick={() => void openHistory(obj)}
                              title={obj.name}
                            >
                              <img src={evidence(obj.references[0].image_sha)} alt={obj.name} />
                            </button>
                          ))}
                        </div>
                        {!objects.length && (
                          <>
                            <p class="muted">
                              {t(
                                "Register an object from the camera, upload references, or load the labeled demo dataset.",
                              )}
                            </p>
                            <button class="button secondary" onClick={() => setModal("teach")}>
                              <Plus size={16} />
                              {t("Upload references")}
                            </button>
                            {robot.state?.mode === "synthetic" && (
                              <button
                                class="text-button"
                                disabled={busy}
                                onClick={() =>
                                  void act(async () => {
                                    await post("/demo");
                                    await refresh();
                                  }, t("Scripted Python/OpenCV demo: 3 fixture objects and authored assertions. No model inference."))
                                }
                              >
                                <Layers size={16} />
                                {t("Load demo data")}
                              </button>
                            )}
                          </>
                        )}
                      </section>
                      <section class="panel activity-panel">
                        <div class="section-title">
                          <h2>{t("Session activity")}</h2>
                          <Activity size={18} />
                        </div>
                        <div class="event-list">
                          {robot.state?.events.slice(0, 4).map((event) => (
                            <div class="event" key={event.id}>
                              <span class="event-dot" />
                              <div>
                                <strong>{label(event.kind)}</strong>
                                <small>{event.message}</small>
                              </div>
                              <time>{timeOf(event.at)}</time>
                            </div>
                          ))}
                        </div>
                      </section>
                    </div>
                  </details>
                </>
              )}
            </WorkspaceShell>
          )}
          {tab === "inspect" && missionView === "checklists" && (
            <Inspect
              objects={objects}
              checklists={checklists}
              reports={reports}
              robot={robot}
              busy={busy}
              act={act}
              refresh={refresh}
              create={() => setModal("checklist")}
            />
          )}
          {tab === "library" && memoryView === "objects" && (
            <>
              <div class="section-toolbar">
                <span>{t("{count} objects · shared with the CLI", { count: objects.length })}</span>
                <button class="button primary" onClick={() => openRegistration()}>
                  <Camera size={18} />
                  {t("Register object")}
                </button>
                <button class="button primary" onClick={() => setModal("teach")}>
                  <Plus size={18} />
                  {t("Upload references")}
                </button>
              </div>
              {objects.length ? (
                <div
                  class="object-grid workspace-list"
                  tabIndex={0}
                  aria-label={t("Saved objects")}
                >
                  {objects.map((obj, i) => (
                    <button class="object-card" key={obj.id} onClick={() => void openHistory(obj)}>
                      <div class="object-picture">
                        <img src={evidence(obj.references[0].image_sha)} alt={obj.name} />
                        <span class="object-number">{String(i + 1).padStart(2, "0")}</span>
                      </div>
                      <div class="object-details">
                        <div>
                          <h3>{obj.name}</h3>
                          <p>{t("{count} reference images", { count: obj.references.length })}</p>
                        </div>
                        <ArrowUpRight size={20} />
                      </div>
                    </button>
                  ))}
                </div>
              ) : (
                <Empty title={t("Start with an object")}>
                  {t("Register from the camera or upload cropped reference images.")}
                </Empty>
              )}
            </>
          )}
          <footer class="content-footer">
            <span>PUPPYPI FIELD CONSOLE</span>
            <span>{t("Operator console")}</span>
          </footer>
        </main>
      </div>
      {notice && !(tab === "control" && robot.controlFailure) && (
        <div class="toast" role="status">
          <span>{notice}</span>
          <button aria-label={t("Dismiss notification")} onClick={() => setNotice("")}>
            <X size={18} />
          </button>
        </div>
      )}
      {modal === "camera" && (
        <Modal title={t("Camera tools")} onClose={() => setModal(null)}>
          <CameraTools
            robot={robot}
            onSaved={(capture) => {
              setSnapshot(capture);
              setModal(null);
            }}
            onError={setNotice}
            onRegister={() => openRegistration()}
          />
          {snapshot && (
            <>
              <p>
                {t("Saved capture")}: {snapshot.frame_id}
              </p>
              <button
                class="button secondary"
                onClick={() => {
                  setModal(null);
                  openMemoryCapture(snapshot);
                }}
              >
                {t("Use capture in memory")}
              </button>
              <button class="button secondary" onClick={() => openRegistration(snapshot)}>
                {t("Register object from capture")}
              </button>
            </>
          )}
        </Modal>
      )}
      {modal === "settings" && (
        <Modal title={t("Console settings")} onClose={() => setModal(null)}>
          <label>
            {t("Language")}
            {languagePicker}
          </label>
          <p class="muted">
            {t("UI context is restored; controls always require explicit arming.")}
          </p>
          <button
            class="button secondary"
            onClick={() =>
              void act(async () => {
                robot.stop();
                await api("/session", { method: "DELETE" });
                setModal(null);
                setAuth("unpaired");
              })
            }
          >
            <LogOut size={18} />
            {t("Sign out this device")}
          </button>
        </Modal>
      )}
      {modal === "health" && <TelemetryConsole robot={robot} onClose={() => setModal(null)} />}
      {modal === "source" && (
        <Modal title={t("Source and implementation")} onClose={() => setModal(null)}>
          <div class="camera-note">
            <ShieldCheck size={16} />
            <span>
              {robot.state?.mode === "synthetic"
                ? t(
                    "Scripted Python/OpenCV scene with predefined objects and poses; kinematic preview, no RL policy or physical verification.",
                  )
                : robot.state?.mode === "simulation"
                  ? t(robot.state.simulation?.backend === "hiwonder_sdk_qemu_v1"
                      ? "Hiwonder robot model and adapted original launch · Gazebo physics/RGB · Original Hiwonder SDK via QEMU. Authored room/camera and virtual servo I/O; not the complete manufacturer hardware workflow, a native x64 port or physical validation."
                      : robot.state.simulation?.backend === "custom_kdl_trot_v1"
                        ? "Hiwonder robot model · Gazebo physics/RGB · Project classical gait + KDL IK. Authored room and virtual camera; no Hiwonder gait SDK or RL."
                        : "Gazebo backend has not been verified. Inspect the selected runtime before making controller claims.")
                  : t(
                      "ACK confirms adapter receipt. Measured position and motion feedback are unavailable.",
                    )}
            </span>
          </div>
          {robot.state?.simulation?.backend === "hiwonder_sdk_qemu_v1" && (
            <p class="hint">
              {t("Original SDK profile")}: {robot.state.simulation.backend_status?.profile || t("Unavailable")}
              {" · "}{robot.state.simulation.backend_status?.callback || t("Unavailable")}
              <br />
              {t("Physical model")}:{" "}
              {robot.state.simulation.physical_model === "puppypi_published_specs_v1"
                ? t("Vendor geometry + published mass/servo specs (unvalidated)")
                : robot.state.simulation.physical_model === "vendor_cad_v1"
                  ? t("Vendor CAD defaults (placeholder mass)")
                  : t("Unavailable")}
              <br />
              {t("Servo target policy")}: {robot.state.simulation.backend_status?.servo_policy?.method === "original_sdk_output_and_board_setPulse_v1"
                ? t("Actual SDK pulses through original board clipping/rejection; virtual targets, not measured joints.")
                : t("Unavailable")}
              <br />
              {t("Camera model")}: {robot.state.simulation.camera_model === "pi_backup_brown_v1"
                ? t("Gazebo projection + OpenCV lens distortion from backed-up calibration; physical mount unverified.")
                : robot.state.simulation.camera_model === "authored_ideal_v1"
                  ? t("Authored ideal Gazebo camera") : t("Unavailable")}
            </p>
          )}
          <p class="hint">
            {t(
              "Lease {seconds}s · stale frames or a lost session revoke control. Keep the physical stop available.",
              { seconds: robot.state?.control.lease_s || 0.45 },
            )}
          </p>
          <p class="hint">{t("Neutral posture · forward / turn only")}</p>
          <ImplementationInfo />
        </Modal>
      )}
      {modal === "teach" && (
        <Modal title={t("Upload reference images")} onClose={() => setModal(null)}>
          <p class="muted">
            {t(
              "Use 1\u20138 tightly cropped views. PNG/JPEG, up to 4 MB each and 6 MB per request.",
            )}
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const form = new FormData(e.currentTarget);
              void act(async () => {
                await api("/objects", { method: "POST", body: form });
                await refresh();
                setModal(null);
              }, t("Object saved to the library."));
            }}
          >
            <label>
              {t("Object name")}
              <input
                name="name"
                required
                maxLength={120}
                placeholder={t("For example: Blue tool case")}
              />
            </label>
            <label class="upload-field">
              <Upload size={24} />
              <span>{t("Choose reference images")}</span>
              <input name="files" type="file" accept="image/png,image/jpeg" multiple required />
            </label>
            <button class="button primary wide" disabled={busy}>
              {busy ? <LoaderCircle class="spin" size={18} /> : <Check size={18} />}{" "}
              {t("Save to library")}
            </button>
          </form>
        </Modal>
      )}
      {registration && (
        <EnrollmentConsole
          robot={robot}
          capture={registration.capture}
          target={registration.target}
          onClose={() => setRegistration(null)}
          onSaved={async () => {
            await refresh();
            setMemoryView("objects");
            setTab("library");
          }}
        />
      )}
      {modal === "checklist" && (
        <Modal title={t("Create checklist")} onClose={() => setModal(null)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const form = new FormData(e.currentTarget);
              void act(async () => {
                await post("/checklists", {
                  name: form.get("name"),
                  items: form
                    .getAll("objects")
                    .map((id) => ({ object_id: id, station: form.get("station") })),
                });
                await refresh();
                setModal(null);
              });
            }}
          >
            <label>
              {t("Checklist name")}
              <input name="name" required placeholder={t("Workbench readiness")} />
            </label>
            <label>
              {t("Expected station")}
              <input name="station" defaultValue="Station_A" required />
            </label>
            <fieldset>
              <legend>{t("Expected objects")}</legend>
              {objects.map((obj) => (
                <label class="check-row" key={obj.id}>
                  <Checkbox name="objects" value={obj.id} />
                  <img src={evidence(obj.references[0].image_sha)} alt="" />
                  {obj.name}
                </label>
              ))}
            </fieldset>
            <button class="button primary wide" disabled={busy || !objects.length}>
              {t("Create checklist")}
              <Plus size={16} />
            </button>
          </form>
        </Modal>
      )}
      {selected && (
        <Modal
          title={selected.name}
          onClose={() => {
            setSelected(null);
            setHistory(null);
          }}
        >
          <div class="history-refs">
            {selected.references.map((ref) => (
              <img key={ref.image_sha} src={evidence(ref.image_sha)} alt={t("Reference image")} />
            ))}
          </div>
          <button
            class="button secondary"
            onClick={() =>
              openRegistration(null, {
                id: selected.id,
                name: selected.name,
                gallery_revision: selected.gallery_revision,
              })
            }
          >
            <Camera size={18} />
            {t("Add camera views")}
          </button>
          <details>
            <DisclosureSummary>{t("Reference methods and provenance")}</DisclosureSummary>
            <p>
              {t(
                "Names and view grouping are supplied by the operator. Registration does not qualify recognition accuracy.",
              )}
            </p>
            {selected.references.map((ref) => (
              <pre class="registration-lineage">
                {JSON.stringify(ref.lineage ?? { source: "legacy_source_unknown" }, null, 2)}
              </pre>
            ))}
          </details>
          <form
            class="rename-row"
            onSubmit={(e) => {
              e.preventDefault();
              const name = new FormData(e.currentTarget).get("name");
              void act(async () => {
                const obj = await api<ObjectRecord>(`/objects/${selected.id}`, {
                  method: "PATCH",
                  body: JSON.stringify({ name }),
                });
                setSelected(obj);
                await refresh();
              });
            }}
          >
            <label>
              {t("Object name")}
              <input name="name" value={selected.name} required />
            </label>
            <button class="button secondary" disabled={busy}>
              {t("Rename")}
            </button>
          </form>
          <h3>
            <HistoryIcon size={18} />
            {t("Observation history")}
          </h3>
          <p class="hint">{t("A past sighting does not establish the current location.")}</p>
          {!!history?.automatic_sightings?.length && (
            <section aria-label="Automatic model sightings">
              <h3>Automatic model sightings</h3>
              {history.automatic_sightings.map((sighting) => (
                <article class="search-sighting" key={sighting.search_id}>
                  <strong>
                    {sighting.station} · {when(sighting.captured_at)}
                  </strong>
                  <small>Learned inference + custom multi-view geometry · {sighting.mode}</small>
                  <div>
                    {sighting.evidence_views.map((view) => (
                      <a
                        key={view.ordinal}
                        href={evidence(view.frame.image_sha)}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <img
                          src={evidence(view.frame.image_sha)}
                          alt={`Automatic model sighting view ${view.ordinal + 1}`}
                        />
                      </a>
                    ))}
                  </div>
                </article>
              ))}
            </section>
          )}
          {!history ? (
            <p>{t("Loading evidence\u2026")}</p>
          ) : history.observations.length ? (
            history.observations.map((obs) => (
              <div class="observation-row" key={obs.id}>
                <a href={evidence(obs.image_sha)} target="_blank" rel="noreferrer">
                  <img
                    src={evidence(obs.image_sha)}
                    alt={t("Evidence: {name}", { name: label(obs.assertion) })}
                  />
                </a>
                <div>
                  <strong>
                    {label(obs.assertion)} · {obs.station}
                  </strong>
                  <small>
                    {when(obs.captured_at)} · {obs.mode} · {obs.source}
                  </small>
                  <small>
                    {String(
                      obs.provenance.capture_time_basis ||
                        obs.provenance.source ||
                        "No capture metadata",
                    )}
                  </small>
                </div>
              </div>
            ))
          ) : history.automatic_sightings?.length ? null : (
            <Empty title={t("No observations yet")}>
              {t("Record camera evidence in Inspect to build a history.")}
            </Empty>
          )}
          <button
            class="button danger-outline wide"
            disabled={busy}
            onClick={() => {
              if (
                confirm(
                  t("Archive {name}? Existing evidence will be preserved.", {
                    name: selected.name,
                  }),
                )
              )
                void act(async () => {
                  await api(`/objects/${selected.id}`, { method: "DELETE" });
                  setSelected(null);
                  await refresh();
                });
            }}
          >
            {t("Archive object")}
          </button>
        </Modal>
      )}
    </div>
  );
}

function Inspect({
  objects,
  checklists,
  reports,
  robot,
  busy,
  act,
  refresh,
  create,
}: {
  objects: ObjectRecord[];
  checklists: Checklist[];
  reports: Report[];
  robot: Robot;
  busy: boolean;
  act: (work: () => Promise<unknown>, success?: string) => Promise<void>;
  refresh: () => Promise<void>;
  create: () => void;
}) {
  const [selectedId, setSelectedId] = useState("");
  const [reportId, setReportId] = useState("");
  const report = reports.find((r) => r.id === reportId) || reports[0];
  return (
    <div class="inspect-grid">
      <section>
        <div class="panel">
          <div class="section-title">
            <h2>{t("Checklist assessment")}</h2>
            <button class="text-button" onClick={create} disabled={!objects.length}>
              <Plus size={16} />
              {t("Create new")}
            </button>
          </div>
          <p class="muted">
            {t(
              "Assess recorded evidence. This action does not move the robot or recognize objects automatically.",
            )}
          </p>
          <div class="run-row">
            <label class="grow">
              Checklist
              <Select
                value={selectedId || checklists[0]?.id || ""}
                onChange={(e) => setSelectedId(e.currentTarget.value)}
              >
                <option value="" disabled>
                  {t("Choose a checklist")}
                </option>
                {checklists.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </Select>
            </label>
            <button
              class="button primary"
              disabled={busy || !checklists.length}
              onClick={() =>
                void act(async () => {
                  const r = await post<Report>(
                    `/checklists/${selectedId || checklists[0].id}/inspect`,
                  );
                  setReportId(r.id);
                  await refresh();
                })
              }
            >
              <ClipboardCheck size={18} />
              {t("Assess")}
            </button>
          </div>
        </div>
        {report ? (
          <section class="panel report-panel">
            <div class="section-title">
              <div>
                <span class="eyebrow">INSPECTION REPORT</span>
                <h2>{report.checklist.name}</h2>
              </div>
              <a
                class="icon-button"
                aria-label={t("Download report ZIP")}
                href={`/api/reports/${report.id}/download`}
                onClick={(event) => {
                  event.preventDefault();
                  void saveURL(
                    `/api/reports/${report.id}/download`,
                    `puppypi-report-${report.id}.zip`,
                  ).catch(showExportError);
                }}
              >
                <Download size={20} />
              </a>
            </div>
            <div class="report-meta">
              <span>{when(report.created_at)}</span>
              <Badge tone="amber">{report.mode}</Badge>
            </div>
            <div class="result-counts">
              {(["pass", "fail", "unknown"] as const).map((s) => (
                <div class={s} key={s}>
                  <strong>{report.summary[s]}</strong>
                  <span>{label(s)}</span>
                </div>
              ))}
            </div>
            <div class="findings">
              {report.findings.map((f, i) => (
                <div class="finding" key={i}>
                  <figure class="finding-image">
                    <img
                      src={evidence(f.evidence[0]?.image_sha || f.reference_image_sha)}
                      alt={t(
                        f.evidence.length
                          ? "Recorded assertion image"
                          : "Enrollment reference only",
                      )}
                    />
                    <figcaption>
                      {t(
                        f.evidence.length
                          ? "Recorded assertion image"
                          : "Reference only; no observation",
                      )}
                    </figcaption>
                  </figure>
                  <div>
                    <strong>{f.object_name}</strong>
                    <small>
                      {f.expected_station} · {label(f.reason)}
                    </small>
                  </div>
                  <Badge
                    tone={f.status === "pass" ? "green" : f.status === "fail" ? "red" : "amber"}
                  >
                    {label(f.status)}
                  </Badge>
                </div>
              ))}
            </div>
            <p class="hint">
              {t("Findings reflect evidence at assessment time. Unknown does not mean absent.")}
            </p>
            {reports.length > 1 && (
              <label>
                {t("Saved reports")}
                <Select value={report.id} onChange={(e) => setReportId(e.currentTarget.value)}>
                  {reports.map((r) => (
                    <option key={r.id} value={r.id}>
                      {when(r.created_at)} · {r.checklist.name}
                    </option>
                  ))}
                </Select>
              </label>
            )}
          </section>
        ) : (
          <Empty title={t("No reports yet")}>
            {t("Create a checklist, record evidence, then run an assessment.")}
          </Empty>
        )}
      </section>
      <aside class="panel capture-panel">
        <div class="section-title">
          <h2>{t("Capture evidence")}</h2>
          <Camera size={18} />
        </div>
        <CameraView robot={robot} compact />
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            const frame_id = robot.displayed.current;
            void act(async () => {
              await post("/observations", {
                object_id: f.get("object"),
                station: f.get("station"),
                assertion: f.get("assertion"),
                visibility: Number(f.get("visibility")),
                frame_id,
              });
              await refresh();
            }, t("Image and operator assertion saved."));
          }}
        >
          <label>
            {t("Object")}
            <Select name="object" required>
              <option value="">{t("Choose an object")}</option>
              {objects.map((o) => (
                <option value={o.id} key={o.id}>
                  {o.name}
                </option>
              ))}
            </Select>
          </label>
          <label>
            {t("Observed station")}
            <input name="station" required defaultValue="Station_A" />
          </label>
          <div class="form-split">
            <label>
              {t("Assertion")}
              <Select name="assertion">
                <option value="present">{t("Present")}</option>
                <option value="absent">{t("Absent")}</option>
                <option value="unknown">{t("Unknown")}</option>
              </Select>
            </label>
            <label>
              {t("Visibility")}
              <Select name="visibility">
                <option value="1">{t("Clear view")}</option>
                <option value="0.3">{t("Obstructed")}</option>
              </Select>
            </label>
          </div>
          <button
            class="button primary wide"
            disabled={busy || !robot.online || !robot.state?.camera.fresh || !objects.length}
          >
            <Camera size={18} />
            {t("Capture & record")}
          </button>
          <p class="hint">
            {t(
              "Your assertion is linked to the displayed frame and capture time. Stale frames are rejected.",
            )}
          </p>
        </form>
      </aside>
    </div>
  );
}

render(<App />, document.getElementById("app")!);
if ("serviceWorker" in navigator && import.meta.env.PROD) {
  window.addEventListener("load", () => {
    void navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}
