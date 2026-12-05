import { useState } from "preact/hooks";
import { Play, Square } from "lucide-preact";
import { Modules } from "./Modules";
import { useAdminActions } from "./inventoryRequests";
import { useFleetInventory, type FleetRobot } from "./useFleetInventory";

function status(robot: FleetRobot) {
  if (robot.operation?.state === "running")
    return robot.operation.action === "start" ? "Starting" : "Stopping";
  if (!robot.connected && robot.operation?.action === "stop" && robot.operation.state === "succeeded")
    return "Stopped";
  if (robot.maintenance) return "Maintenance hold";
  if (robot.fault) return "Controller fault";
  if (robot.mode === "physical" && robot.connected && robot.fresh) {
    if (!robot.drive_enabled) return "Camera ready · Drive off";
    return robot.armed ? "Drive armed" : robot.drive_ready ? "Drive ready" : "Drive locked";
  }
  if (robot.fresh && robot.bridge_ready) return robot.armed ? "Drive armed" : "Ready";
  return robot.connected ? "Waiting for camera" : "Offline";
}

export function FleetAdmin() {
  const { inventory, error, actionError, lifecycle, busy } = useFleetInventory();
  const moduleActions = useAdminActions();
  const [selected, setSelected] = useState<string | null>(null);

  const online = !!inventory && !error;
  const canManageSimulators = online && inventory.lifecycle_available;
  return (
    <section class="fleet-admin" aria-label="Robot fleet">
      {error && <p role="alert" class="host-admin-error">{error}</p>}
      {online && !canManageSimulators &&
        <p role="alert" class="host-admin-error">
          {inventory.lifecycle_error ?? "Simulator deployment service unavailable."} Live robot status and modules are available.
        </p>}
      {actionError && <p role="alert" class="host-admin-error">{actionError}</p>}
      {!inventory && !error && <p role="status" class="host-admin-note">Reading robot state…</p>}
      <div class="fleet-admin-rows" key="robot-rows">
        {inventory?.robots.map(robot => (
          <article class="fleet-admin-row" aria-label={robot.name} key={robot.id}>
            <header>
              <h2>{robot.name}</h2>
              <span class="host-admin-note">{robot.mode === "physical" ? "Physical" : "Simulation"}</span>
              <span class="fleet-admin-status" role="status">{online ? status(robot) : "Live status unavailable"}</span>
            </header>
            <div class="fleet-admin-actions">
              {robot.mode === "simulation" && <>
              <button type="button" class="button secondary" disabled={!canManageSimulators || busy || (robot.bridge_ready && robot.fresh && !robot.maintenance)}
                onClick={() => void lifecycle(robot.id, "start")}><Play size={15} />Start simulator</button>
              <button type="button" class="button secondary" disabled={!canManageSimulators || busy || status(robot) === "Stopped"}
                onClick={() => void lifecycle(robot.id, "stop")}><Square size={15} />Stop simulator</button>
              </>}
              <button type="button" class="button secondary" aria-expanded={selected === robot.id}
                onClick={() => setSelected(selected === robot.id ? null : robot.id)}>Modules</button>
            </div>
            {robot.fault && <p class="host-admin-note">{robot.fault}</p>}
            {robot.operation?.error && <p role="alert" class="host-admin-error">{robot.operation.error}</p>}
            {robot.operation?.stop?.acknowledged_at &&
              <p class="host-admin-note">SDK zero confirmed · <code>{robot.operation.stop.request_id}</code></p>}
            {selected === robot.id && <Modules key={robot.id} path={`/fleet/robots/${robot.id}/modules`} actions={moduleActions} />}
          </article>
        ))}
      </div>
    </section>
  );
}
