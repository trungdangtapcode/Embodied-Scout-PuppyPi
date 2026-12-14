import { t } from "../../../shared/i18n";

export type Plan = {
  exploration: {
    max_duration_s: number;
    target_coverage: number;
    max_frontiers: number;
    max_no_progress_s: number;
    return_to_origin: boolean;
  };
  vla: {
    max_loops: number;
    max_loops_per_target: number;
    inference_hz: number;
    model: "lightnav-0.5" | "minicpm-robottrack";
    preserve_history: boolean;
    max_retries: number;
  };
  mapping: { backend: "artdeco"; stream_hz: number; auto_save_interval_s: number };
  multi_agent: { enabled: boolean; max_agents: number; shared_map: boolean };
};

export type Section = keyof Plan;
type Group<K extends Section> = {
  [P in keyof Plan[K]]: Plan[K][P] extends number ? P : never;
}[keyof Plan[K]];
type Field = { [K in Section]: Group<K> }[Section];
type Bounds = { min: number; max: number; step: number };

export type Profile = {
  schema_version: 1;
  revision: number;
  settings: Plan;
  defaults: Plan;
  limits: Record<Field, Bounds>;
  host: {
    vla_enabled: boolean;
    vla_backend: string;
    follow_enabled: boolean;
    mapping_enabled: boolean;
  };
};

export const sections = [
  ["vla", "VLA limits"],
  ["exploration", "Mission"],
  ["mapping", "Mapping"],
  ["multi_agent", "Team"],
] as const;

type NumericField<K extends Field> = {
  group: { [S in Section]: K extends Group<S> ? S : never }[Section];
  label: string;
  unit?: string;
  hint?: string;
  panel?: Section;
};

export const fields: { [K in Field]: NumericField<K> } = {
  max_loops: {
    group: "vla",
    label: "Max VLA loops",
    hint: "Per robot, per run. Failed calls count.",
  },
  max_loops_per_target: {
    group: "vla",
    label: "Loops per target",
    hint: "One Follow instruction counts as one target.",
  },
  inference_hz: {
    group: "vla",
    label: "Inference rate limit",
    unit: "Hz",
    hint: "Only new camera frames count.",
  },
  max_duration_s: {
    group: "exploration",
    panel: "vla",
    label: "Run time limit",
    unit: "s",
    hint: "Includes time spent waiting for frames.",
  },
  max_retries: { group: "vla", label: "Retries per target" },
  target_coverage: {
    group: "exploration",
    label: "Coverage goal",
    unit: "%",
    hint: "Desired share of the room to map.",
  },
  max_frontiers: {
    group: "exploration",
    label: "Frontier limit",
    hint: "Maximum number of unexplored boundaries to visit.",
  },
  max_no_progress_s: {
    group: "exploration",
    label: "Time without progress",
    unit: "s",
    hint: "When to request a new route.",
  },
  stream_hz: {
    group: "mapping",
    label: "Map stream rate",
    unit: "Hz",
    hint: "Maximum camera samples sent to ARTDECO per second.",
  },
  auto_save_interval_s: { group: "mapping", label: "Save map every", unit: "s" },
  max_agents: { group: "multi_agent", label: "Robot limit" },
};

export type NumberKey = Field;

export function displayedValue(plan: Plan, key: Field): number {
  const section: Record<string, unknown> = plan[fields[key].group];
  const value = section[key] as number;
  return key === "target_coverage" ? Number((value * 100).toFixed(8)) : value;
}

export function bounds(profile: Profile, key: Field): Bounds {
  const limit = profile.limits[key];
  if (key !== "target_coverage") return limit;
  return {
    min: Math.round(100 * limit.min),
    max: Math.round(100 * limit.max),
    step: Math.round(100 * limit.step),
  };
}

export function errorFor(profile: Profile, draft: Plan, key: Field) {
  const value = displayedValue(draft, key);
  const { min, max, step } = bounds(profile, key);
  if (!Number.isFinite(value) || value < min || value > max)
    return t("Enter a value from {min} to {max}.", { min, max });
  if (Math.abs(value / step - Math.round(value / step)) > 1e-7)
    return t("Use increments of {step}.", { step });
  return "";
}

export function callLimit(plan: Plan) {
  const { max_loops, max_loops_per_target, inference_hz } = plan.vla;
  // The first frame can be admitted immediately. Round tenths before multiplying.
  const timeLimit = Math.ceil(
    (plan.exploration.max_duration_s * Math.round(inference_hz * 10)) / 10,
  );
  const limit = Math.min(max_loops, max_loops_per_target, timeLimit);
  const reason =
    limit === max_loops
      ? t("Total loop budget")
      : limit === max_loops_per_target
        ? t("Per-target cap")
        : t("Time and rate cap");
  return { limit, reason };
}
