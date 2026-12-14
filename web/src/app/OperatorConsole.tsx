import { Checkbox, DisclosureSummary } from "../shared/UIControls";
import type { Ref } from "preact";
import { useCallback, useImperativeHandle, useState } from "preact/hooks";
import {
  Activity,
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  ArrowUpRight,
  Camera,
  ChevronRight,
  CircleStop,
  ClipboardCheck,
  FolderOpen,
  History as HistoryIcon,
  Layers,
  LogOut,
  Plus,
  Radio,
  RefreshCw,
  ScanLine,
  ShieldCheck,
  SlidersHorizontal,
  Square,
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
import "../shared/style.css";
import "./field-console.css";
import { t, type Locale } from "../shared/i18n";
import { api, evidence, post, robotId, timeOf } from "../shared/api";
import { Modal } from "../shared/Modal";
import { ObjectHistoryDialog } from "../features/library/ObjectHistoryDialog";
import { ObjectLibrary } from "../features/library/ObjectLibrary";
import { ReferenceUpload } from "../features/library/ReferenceUpload";
import { type Robot, useRobot } from "../features/drive/useRobot";
import { RoomConsole } from "../features/memory/RoomConsole";
import { SearchConsole } from "../features/missions/SearchConsole";
import { TrackingConsole } from "../features/tracking/TrackingConsole";
import { FleetSelector } from "./FleetSelector";
import { SourceDialog } from "./ImplementationInfo";
import { DrivePad } from "../features/drive/DrivePad";
import { CameraTools } from "../features/replay/CameraTools";
import { CameraToolsButton, CameraToolsDialog } from "../features/replay/CameraToolsDialog";
import type { Snapshot } from "../features/replay/recordings";
import { useLiveCapture } from "../features/replay/useLiveCapture";
import { TelemetryConsole } from "../features/telemetry/TelemetryConsole";
import { ReplayConsole } from "../features/replay/ReplayConsole";
import { useRecordingCommand } from "../features/replay/useRecordingCommand";
import { PhoneObserver } from "../features/camera/PhoneObserver";
import { VisionConsole } from "../features/missions/VisionConsole";
import { EnrollmentConsole, type AppendTarget } from "../features/registration/EnrollmentConsole";
import "./mission-console.css";
import "../shared/controls.css";
import "../features/drive/teleoperation.css";
import "./native-console.css";
import { WorkspaceShell } from "./WorkspaceShell";
import { WorkspaceTabs } from "./WorkspaceTabs";
import { WaypointConsole } from "../features/missions/WaypointConsole";
import { WorldModelConsole } from "../features/world_model/WorldModelConsole";
import { useConsoleNavigation, type Tab } from "./useConsoleNavigation";
import type { NativeNavigationHandler } from "./useNativeNavigation";
import { LanguagePicker } from "./LanguagePicker";
import { useEvidenceNotebook } from "./useEvidenceNotebook";

import { CameraView } from "../features/camera/CameraView";
import { Inspect } from "../features/missions/Inspect";
import { ExplorationEntry } from "../features/missions/exploration/ExplorationSettings";
import { statusLabel } from "../shared/statusLabel";

const observeTools = [
  ["live", "Camera"],
  ["track", "Track target"],
  ["detect", "Compare objects"],
  ["phone", "Phone camera"],
] as const;
const missionTools = [
  ["waypoints", "Waypoints"],
  ["search", "Station search"],
  ["checklists", "Checklists"],
] as const;
const memoryTools = [
  ["objects", "Library"],
  ["room", "Room memory"],
  ["world3d", "3D World"],
] as const;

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

type OperatorConsoleProps = {
  locale: Locale;
  changeLocale: (locale: Locale) => void;
  endSession: (reason?: string) => void;
  navigationHandler: Ref<NativeNavigationHandler>;
};

export function OperatorConsole({
  locale,
  changeLocale,
  endSession,
  navigationHandler,
}: OperatorConsoleProps) {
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
  const [memoryCapture, setMemoryCapture] = useState<Snapshot | null>(null);
  const [trackingStopTarget, setTrackingStopTarget] = useState<string | null>(null);
  const { objects, checklists, reports, refresh } = useEvidenceNotebook(setNotice);
  const expireSession = useCallback(() => {
    endSession(t("This device is no longer paired. Enter the host pairing code again."));
  }, [endSession]);
  const robot = useRobot(true, setNotice, expireSession);
  const liveCapture = useLiveCapture(robot, setNotice);
  const recording = useRecordingCommand(setNotice);
  const changeLanguage = (value: Locale) => {
    robot.disarm();
    changeLocale(value);
    setNotice("");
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
  const signOut = () =>
    void act(async () => {
      robot.disarm();
      await api("/session", { method: "DELETE" });
      endSession();
    });
  const switchTab = (next: Tab) => {
    if (next !== tab && (robot.armed || tab === "control")) robot.disarm();
    setTab(next);
  };
  const openMemoryCapture = (capture: Snapshot) => {
    robot.disarm();
    setMemoryCapture(capture);
    setMemoryView("room");
    setTab("library");
  };
  const openRegistration = (
    capture: Snapshot | null = null,
    target: AppendTarget | null = null,
  ) => {
    robot.disarm();
    setSelected(null);
    setModal(null);
    setRegistration({ capture, target });
  };
  const openInspect = () => {
    setMissionView("checklists");
    switchTab("inspect");
  };
  const openTelemetry = () => {
    robot.disarm();
    setModal("telemetry");
  };
  const openObserve = (view: "live" | "track" | "detect" | "phone") => {
    robot.disarm();
    setMonitorView(view);
  };
  useImperativeHandle(navigationHandler, () => ({
    back: () => {
      robot.disarm();
      const dialogs = [...document.querySelectorAll<HTMLDialogElement>("dialog[open]")];
      const top = dialogs.at(-1);
      if (top) {
        if (top.dispatchEvent(new Event("cancel", { cancelable: true })) && top.open) top.close();
        return "handled";
      }
      return backDestination();
    },
    onError: setNotice,
  }));

  const navigation = getNavigation();
  const selectedNav = navigation.find((n) => n.id === tab)!;
  const operatorNotice = notice && !(tab === "control" && robot.controlFailure) ? (
    <div class="console-notice" role="status">
      <span>{notice}</span>
      <button type="button" aria-label={t("Dismiss notification")} onClick={() => setNotice("")}>
        <X size={18} />
      </button>
    </div>
  ) : null;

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
            onClick={signOut}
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
          {robotId && <FleetSelector onSwitch={robot.disarm} onExpired={expireSession} />}
          {tab === "monitor" && monitorView !== "live" && monitorView !== "track" && (
            <WorkspaceTabs
              label={t("Observe tools")}
              options={observeTools}
              value={monitorView}
              onChange={openObserve}
              compact
            />
          )}
          {tab === "library" && (
            <WorkspaceTabs
              label={t("Memory tools")}
              options={memoryTools}
              value={memoryView}
              onChange={setMemoryView}
              compact
            />
          )}
          {tab === "inspect" && (
            <WorkspaceTabs
              label={t("Mission tools")}
              options={missionTools}
              value={missionView}
              compact
              onChange={(view) => {
                if (view === "waypoints") robot.disarm();
                setMissionView(view);
              }}
            />
          )}
          <div class="topbar-actions">
            <button
              class="source-button"
              aria-label={t("Source")}
              onClick={() => {
                robot.disarm();
                setModal("source");
              }}
            >
              <ShieldCheck size={16} />
              <span>{t("Source")}</span>
            </button>
            <button
              class="source-button"
              aria-label={t("Telemetry")}
              title={t("Telemetry")}
              onClick={openTelemetry}
            >
              <Activity size={16} />
              <span>{t("Telemetry")}</span>
            </button>
            <CameraToolsButton
              saved={!!liveCapture.saved}
              onOpen={() => {
                robot.disarm();
                setModal("camera");
              }}
            />
            <button
              class="source-button"
              aria-label={t("Console settings")}
              title={t("Console settings")}
              onClick={() => {
                robot.disarm();
                setModal("settings");
              }}
            >
              <SlidersHorizontal size={18} />
            </button>
            <span class={`connection ${robot.online ? "" : "offline"}`}>
              {robot.online ? <Wifi size={16} /> : <WifiOff size={16} />}
              <span>{robot.online ? "Host online" : t("Disconnected")}</span>
            </span>
            <button class="stop-button" onClick={robot.emergencyStop}>
              <CircleStop size={18} /> STOP
            </button>
          </div>
        </header>
        <main class="content" data-tab={tab}>
          {!robot.online && tab !== "control" && (
            <div class="banner">
              <WifiOff size={18} />
              {t("Host disconnected. Controls are locked; reconnecting.")}
            </div>
          )}
          {tab !== "control" && operatorNotice}
          {tab === "monitor" && monitorView === "track" && (
            <TrackingConsole
              robot={robot}
              onCamera={() => openObserve("live")}
              stopTarget={trackingStopTarget}
              onStopTarget={setTrackingStopTarget}
            />
          )}
          {tab === "monitor" && monitorView === "detect" && <VisionConsole robot={robot} />}
          {tab === "monitor" && monitorView === "phone" && <PhoneObserver />}
          {tab === "replay" && (
            <ReplayConsole
              recording={recording}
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
                snapshot={memoryCapture}
                onClearSnapshot={() => setMemoryCapture(null)}
              />
            </WorkspaceShell>
          )}
          {tab === "library" && memoryView === "world3d" && <WorldModelConsole robot={robot} />}
          {((tab === "monitor" && monitorView === "live") || tab === "control") && (
            <WorkspaceShell
              kind={tab === "control" ? "drive" : "observe"}
              camera={
                <CameraView
                  robot={robot}
                  driving={tab === "control"}
                  driveNotice={tab === "control" ? operatorNotice : null}
                  onDiagnostics={openTelemetry}
                />
              }
            >
              {tab === "control" ? (
                <DrivePad robot={robot} />
              ) : (
                <>
                  {tab === "monitor" && monitorView === "live" && (
                    <WorkspaceTabs
                      label={t("Observe tools")}
                      options={observeTools}
                      value={monitorView}
                      onChange={openObserve}
                    />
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
                  <CameraTools robot={robot} capture={liveCapture} recording={recording} onError={setNotice} />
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
                            <button key={obj.id} onClick={() => setSelected(obj)} title={obj.name}>
                              <img src={evidence(obj.references[0].image_sha)} alt={obj.name} />
                            </button>
                          ))}
                        </div>
                        {!objects.length && (
                          <>
                            <p class="muted">
                              {t("Register an object from the camera or upload references.")}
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
                                <strong>{statusLabel(event.kind)}</strong>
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
            <ObjectLibrary
              objects={objects}
              onRegister={() => openRegistration()}
              onUpload={() => setModal("teach")}
              onSelect={setSelected}
            />
          )}
          <footer class="content-footer">
            <span>PUPPYPI FIELD CONSOLE</span>
            <span>{t("Operator console")}</span>
          </footer>
        </main>
      </div>
      {modal === "camera" && (
        <CameraToolsDialog
          robot={robot}
          capture={liveCapture}
          recording={recording}
          onClose={() => setModal(null)}
          onError={setNotice}
          onMemory={openMemoryCapture}
          onRegister={openRegistration}
        />
      )}
      {modal === "settings" && (
        <Modal title={t("Console settings")} onClose={() => setModal(null)}>
          <ExplorationEntry />
          <label>
            {t("Language")}
            <LanguagePicker value={locale} onChange={changeLanguage} />
          </label>
          <p class="muted">
            {t("UI context is restored; controls always require explicit arming.")}
          </p>
          <button
            class="button secondary"
            onClick={signOut}
          >
            <LogOut size={18} />
            {t("Sign out this device")}
          </button>
        </Modal>
      )}
      {modal === "telemetry" && <TelemetryConsole robot={robot} onClose={() => setModal(null)} />}
      {modal === "source" && (
        <SourceDialog state={robot.state} onClose={() => setModal(null)} />
      )}
      <ReferenceUpload
        open={modal === "teach"}
        onClose={() => setModal(null)}
        onSaved={() => {
          setNotice(t("Object saved to the library."));
          void refresh().catch((error) => setNotice(error.message));
        }}
      />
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
        <ObjectHistoryDialog
          key={selected.id}
          object={selected}
          onClose={() => setSelected(null)}
          onChanged={() => refresh().catch((error) => setNotice(String(error)))}
          onAddViews={(target) => openRegistration(null, target)}
        />
      )}
    </div>
  );
}
