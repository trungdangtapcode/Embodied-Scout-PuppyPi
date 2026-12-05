import { useId, useState } from "preact/hooks";
import { Copy, RefreshCw } from "lucide-preact";
import { timeOf } from "../shared/api";
import { t } from "../shared/i18n";
import { DisclosureSummary } from "../shared/UIControls";
import { useAdminActions, useAdminReadback, type AdminActions } from "./inventoryRequests";
import { usePolledSnapshot } from "../shared/usePolledSnapshot";
import "./modules.css";

const groups = ["All modules", "Robot", "Evidence", "Workers"] as const;
const statusLabels = {
  ready: "Ready",
  active: "Active",
  waiting: "Waiting",
  blocked: "Blocked",
  fault: "Fault",
  off: "Off",
  idle: "Idle",
  built_in: "Built in",
  unknown: "Unknown",
} as const;
const telemetryStatusLabels = {
  running: "Running",
  waiting: "Waiting",
  warning: "Warning",
  fault: "Fault",
  recording: "Recording",
  stopped: "Stopped",
} as const;

type TelemetryStatus = { status: keyof typeof telemetryStatusLabels; diagnostic: string | null };

type Module = {
  id: string;
  name: string;
  group: typeof groups[number];
  status: keyof typeof statusLabels;
  enabled: boolean | null;
  location: string;
  method: string;
  error?: string;
  diagnostic?: string;
  requirement?: string;
  age_s?: number | null;
  worker_status?: string;
  flag?: string;
  setup?: string;
  start?: string;
  management?: { action: "start" | "stop" | "retain" | null; reason?: string };
  telemetry?: { live: TelemetryStatus; archive: TelemetryStatus } | null;
};
type Inventory = { mode: string; sampled_at: string; worker_inventory_ok: boolean; modules: Module[] };

function ModuleRow({ module, actions, path, locked, hidden }: {
  module: Module;
  actions: AdminActions;
  path: string;
  locked: boolean;
  hidden: boolean;
}) {
  const title = useId();
  const [copied, setCopied] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const { pending, error: actionError } = actions.state(path, module.id);
  const action = module.management?.action;
  const managementNotice = module.enabled === null ? module.management?.reason : undefined;
  const actionLabel = module.id === "telemetry"
    ? { start: "Start recording", stop: "Stop recording", retain: "Keep archive & start recording" }[action ?? "start"]
    : action === "start" ? "Start worker" : "Stop worker";
  return (
    <div class="module-row" hidden={hidden}>
      <details class="module-disclosure" open={expanded} onToggle={event => setExpanded(event.currentTarget.open)}>
        <DisclosureSummary class="module-summary">
          <span class="module-row-grid">
            <span class="module-identity"><strong id={title}>{t(module.name)}</strong><small>{t(module.method)}</small></span>
            <span class={`module-runtime is-${module.status}`}>{t(statusLabels[module.status])}</span>
            <span class="module-setting">{t(module.enabled === null ? "Unknown" : module.enabled ? "Enabled" : "Disabled")}</span>
            <span class="module-location">{t(module.location)}</span>
          </span>
        </DisclosureSummary>
        <div class="module-details">
          <dl>
            <dt>{t("Runs on")}</dt><dd>{t(module.location)}</dd>
            {module.telemetry && <>
              <dt>{t("Live collection")}</dt><dd>{t(telemetryStatusLabels[module.telemetry.live.status])}</dd>
              <dt>{t("Archive recording")}</dt><dd>{t(telemetryStatusLabels[module.telemetry.archive.status])}</dd>
              {module.telemetry.archive.diagnostic && module.telemetry.live.diagnostic && <>
                <dt>{t("Live diagnostic")}</dt><dd>{module.telemetry.live.diagnostic}</dd>
              </>}
            </>}
            {module.worker_status && <><dt>{t("Worker report")}</dt><dd>{module.worker_status}</dd></>}
            {module.age_s != null && module.age_s >= 0 && <>
              <dt>{t(module.group === "Workers" ? "Heartbeat age" : "Frame age")}</dt><dd>{module.age_s.toFixed(1)} s</dd>
            </>}
            {module.error && <><dt>{t("Last diagnostic")}</dt><dd><code>{module.error}</code></dd></>}
            {module.diagnostic && <><dt>{t("Details")}</dt><dd>{module.diagnostic}</dd></>}
          </dl>
          {module.requirement && <p>{t(module.requirement)}</p>}
          {!managementNotice && module.management?.reason && <p>{t(module.management.reason)}</p>}
          {!module.management && module.flag && module.status !== "blocked" && <div class="module-launch">
            <span>{t("Host setting for the next launch")}</span>
            <code>{module.flag}=1</code>
            {module.setup && <span>{t("Setup once")}</span>}
            {module.setup && <code>{module.setup}</code>}
            {module.start && <span>{t("Start worker on the host")}</span>}
            {module.start && <div class="module-command">
              <code id={`module-command-${module.id}`}>{module.start}</code>
              <button class="button secondary" type="button" onClick={async () => {
                try {
                  await navigator.clipboard.writeText(module.start!);
                  setCopied(true);
                } catch {
                  setCopied(false);
                  const code = document.getSelection();
                  const range = document.createRange();
                  const command = document.getElementById(`module-command-${module.id}`);
                  if (!code || !command) return;
                  range.selectNodeContents(command);
                  code.removeAllRanges();
                  code.addRange(range);
                }
              }}><Copy size={14} />{t(copied ? "Copied" : "Copy command")}</button>
            </div>}
          </div>}
        </div>
      </details>
      {(action || pending) && <div class="module-management">
        <button class="button secondary" type="button" aria-describedby={title} disabled={pending || locked}
          onClick={action ? () => void actions.run(path, module.id, `${path}/${module.id}/${action}`) : undefined}>{t(pending ? "Working…" : actionLabel)}</button>
      </div>}
      {managementNotice && <p role="status" class="module-management-notice">{t(managementNotice)}</p>}
      {actionError && <p role="alert" class="module-action-error modules-notice">{actionError}</p>}
    </div>
  );
}

export function Modules({ path, actions }: { path: string; actions: AdminActions }) {
  const { snapshot, error, refreshing, refresh } = usePolledSnapshot<Inventory>(
    path, { intervalMs: 5000, timeoutMs: 3000, pauseWhenHidden: true },
  );
  useAdminReadback(actions, path, refresh);
  const [filter, setFilter] = useState<typeof groups[number]>("All modules");

  return (
    <section class="modules-console" aria-label={t("Module inventory")}>
      <header class="modules-toolbar">
        <div class="module-filters" aria-label={t("Filter modules")}>
          {groups.map((group) => <button key={group} type="button" aria-pressed={filter === group}
            onClick={() => setFilter(group)}>{t(group)}</button>)}
        </div>
        <button class="button secondary" type="button" disabled={refreshing} onClick={() => void refresh()}>
          <RefreshCw size={15} />{t("Refresh")}
        </button>
      </header>
      {snapshot && <div class="modules-snapshot">
        <span>{t({ simulation: "Gazebo simulation", physical: "Physical robot", synthetic: "Synthetic workspace" }[snapshot.mode] ?? snapshot.mode)}</span>
        <time dateTime={snapshot.sampled_at}>{t(error ? "Last snapshot {time}" : "Checked {time}", { time: timeOf(snapshot.sampled_at) })}</time>
      </div>}
      {error && <p class="modules-notice" role="alert">{t("Module status could not be refreshed.")}</p>}
      {!error && snapshot && !snapshot.worker_inventory_ok && <p class="modules-notice" role="status">{t("Worker heartbeats could not be read.")}</p>}
      {!snapshot && !error && <p class="modules-notice" role="status">{t("Checking modules…")}</p>}
      {snapshot && <div class="modules-list" key="module-rows">
        <div class="module-list-head" aria-hidden="true">
          <div class="module-row-grid module-column-head">
            <span>{t("Module")}</span><span>{t("Status")}</span><span>{t("Configuration")}</span><span>{t("Runs on")}</span>
          </div>
        </div>
        {snapshot.modules.map((module) => <ModuleRow key={module.id} module={module} path={path} actions={actions}
          hidden={filter !== "All modules" && module.group !== filter}
          locked={!!error || refreshing} />)}
      </div>}
    </section>
  );
}

export function StandaloneModules() {
  const actions = useAdminActions();
  return <Modules path="/modules" actions={actions} />;
}
