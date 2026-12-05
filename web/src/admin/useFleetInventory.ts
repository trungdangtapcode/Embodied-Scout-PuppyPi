import { useAdminActions, useAdminReadback } from "./inventoryRequests";
import { usePolledSnapshot } from "../shared/usePolledSnapshot";

type SimulatorAction = "start" | "stop";

type Operation = {
  id: string;
  state: "running" | "succeeded" | "failed";
  action: SimulatorAction;
  error?: string;
  stop?: { request_id: string; acknowledged_at: string | null };
};

export type FleetRobot = {
  id: string;
  name: string;
  connected: boolean;
  mode: "physical" | "simulation";
  drive_enabled: boolean;
  drive_ready: boolean;
  fresh: boolean;
  bridge_ready: boolean;
  maintenance: boolean;
  armed: boolean;
  fault: string | null;
  operation: Operation | null;
};

type Inventory = {
  robots: FleetRobot[];
  busy: boolean | null;
  lifecycle_available: boolean;
  lifecycle_error: string | null;
};

export function useFleetInventory() {
  const path = "/fleet/robots";
  const { snapshot: inventory, error, refreshing, refresh } = usePolledSnapshot<Inventory>(
    path, { intervalMs: 750, timeoutMs: 4000 },
  );
  const actions = useAdminActions();
  useAdminReadback(actions, path, refresh);
  const { pending, error: actionError } = actions.state(path, "lifecycle");
  const lifecycle = (robotId: string, action: SimulatorAction) => actions.run(path, "lifecycle", `${path}/${robotId}/${action}`);
  return { inventory, error, actionError, lifecycle, busy: pending || refreshing || !!inventory?.busy };
}
