import { useLayoutEffect, useState } from "preact/hooks";
import type { ObjectRecord } from "../shared/types";
import type { Snapshot } from "../features/replay/recordings";
import type { AppendTarget } from "../features/registration/registrationApi";
export type ModalKind = "teach" | "checklist" | "source" | "telemetry" | "camera" | "settings";
type Registration = { capture: Snapshot | null; target: AppendTarget | null };
type Overlay =
  | { kind: "modal"; name: ModalKind }
  | { kind: "object"; object: ObjectRecord }
  | { kind: "registration"; registration: Registration }
  | null;

export type Tab = "monitor" | "control" | "inspect" | "library" | "replay";
export type ObserveView = "live" | "track" | "detect" | "phone";
type Context = {
  tab: Tab;
  monitorView: ObserveView;
  memoryView: "objects" | "room" | "world3d";
  missionView: "search" | "checklists" | "waypoints";
};
const KEY = "puppypi.console-context.v1";
const defaults: Context = {
  tab: "monitor",
  monitorView: "live",
  memoryView: "objects",
  missionView: "search",
};
function restore(): Context {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) || "null");
    if (saved?.version !== 1) return defaults;
    const allowed = {
      tab: ["monitor", "control", "inspect", "library", "replay"],
      monitorView: ["live", "track", "detect", "phone"],
      memoryView: ["objects", "room", "world3d"],
      missionView: ["search", "checklists", "waypoints"],
    };
    const value = { ...defaults };
    for (const key of Object.keys(allowed) as (keyof Context)[]) {
      if (allowed[key].includes(saved[key])) (value as Record<string, string>)[key] = saved[key];
    }
    return value;
  } catch {
    return defaults;
  }
}
/** Only enumerated UI preferences persist. No task/target, credential or authority. */
export function useConsoleNavigation() {
  const [context, setContext] = useState<Context>(restore);
  const [overlay, setOverlay] = useState<Overlay>(null);
  // Commit the visible workspace before a reload can restore the previous tab.
  useLayoutEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify({ version: 1, ...context }));
    } catch {
      /* Storage unavailable; operation remains explicit and non-restored. */
    }
  }, [context]);
  const set = <K extends keyof Context>(key: K, value: Context[K]) =>
    setContext((v) => ({ ...v, [key]: value }));
  return {
    ...context,
    modal: overlay?.kind === "modal" ? overlay.name : null,
    selected: overlay?.kind === "object" ? overlay.object : null,
    registration: overlay?.kind === "registration" ? overlay.registration : null,
    setModal: (name: ModalKind | null) =>
      setOverlay((old) => (name ? { kind: "modal", name } : old?.kind === "modal" ? null : old)),
    setSelected: (object: ObjectRecord | null) =>
      setOverlay((old) =>
        object ? { kind: "object", object } : old?.kind === "object" ? null : old,
      ),
    setRegistration: (registration: Registration | null) =>
      setOverlay((old) =>
        registration
          ? { kind: "registration", registration }
          : old?.kind === "registration"
            ? null
            : old,
      ),
    backDestination: (): "handled" | "exit" => {
      if (context.tab === "monitor" && context.monitorView !== "live") set("monitorView", "live");
      else if (context.tab === "library" && context.memoryView !== "objects")
        set("memoryView", "objects");
      else if (context.tab === "inspect" && context.missionView !== "search")
        set("missionView", "search");
      else if (context.tab !== "control") set("tab", "control");
      else return "exit";
      return "handled";
    },
    setTab: (v: Tab) => set("tab", v),
    setMonitorView: (v: ObserveView) => set("monitorView", v),
    setMemoryView: (v: Context["memoryView"]) => set("memoryView", v),
    setMissionView: (v: Context["missionView"]) => set("missionView", v),
  };
}
