import { useId, useLayoutEffect, useRef } from "preact/hooks";
import { Checkbox, DisclosureSummary, Select } from "../../../shared/UIControls";
import { t } from "../../../shared/i18n";
import {
  bounds,
  callLimit,
  displayedValue,
  errorFor,
  fields,
  type NumberKey,
  type Plan,
  type Profile,
  type Section,
} from "./profile";

type PanelProps = {
  section: Section;
  profile: Profile;
  draft: Plan;
  change: <K extends Section>(group: K, patch: Partial<Plan[K]>) => void;
};

function Preference({
  title,
  checked,
  onChange,
  disabled = false,
}: {
  title: string;
  checked: boolean;
  onChange: (value: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <label class="explore-row explore-choice">
      {t(title)}
      <Checkbox
        checked={checked}
        disabled={disabled}
        onChange={(event) => onChange(event.currentTarget.checked)}
      />
    </label>
  );
}

function PlanNotice({ message }: { message: string }) {
  return (
    <div class="explore-planning">
      <strong>{t("Plan only")}</strong>
      <span>{t(message)}</span>
    </div>
  );
}

function CallBudget({ draft, profile }: Pick<PanelProps, "draft" | "profile">) {
  const valid = (
    ["max_loops", "max_loops_per_target", "inference_hz", "max_duration_s"] as const
  ).every((key) => !errorFor(profile, draft, key));
  const total = draft.vla.max_loops;
  const budget = valid ? callLimit(draft) : null;
  const host = profile.host;
  const status = host.follow_enabled
    ? t("Next Follow run · {model}", {
        model: host.vla_backend === "lightnav05" ? "LightNav-0.5" : "MiniCPM-RobotTrack",
      })
    : host.vla_enabled
      ? t("Follow is off. This host supports previews only.")
      : t("VLA is off on this host. Saving won’t start it.");
  return (
    <div class="explore-budget">
      <div>
        <h3>{t("Single-target limit")}</h3>
        <output aria-label={t("Effective call limit")} aria-live="polite">
          {budget ? (
            <>
              <b>{budget.limit}</b> / {total} {t("calls")}
            </>
          ) : (
            "—"
          )}
        </output>
      </div>
      <div class="explore-bar" aria-hidden="true">
        <span style={{ width: budget ? String((100 * budget.limit) / total) + "%" : "0%" }} />
      </div>
      <p>
        {budget && <strong>{budget.reason} · </strong>}
        {status}
      </p>
    </div>
  );
}

export function SettingsPanel({ section, profile, draft, change }: PanelProps) {
  const id = useId();
  const preferences = useRef<HTMLDetailsElement>(null);
  const editing = useRef<{ key: NumberKey; raw: string; value: number } | null>(null);
  const invalidRetries = !!errorFor(profile, draft, "max_retries");
  useLayoutEffect(() => {
    if (invalidRetries && preferences.current) preferences.current.open = true;
  }, [invalidRetries, section]);
  function number(key: NumberKey, disabled = false) {
    const { group, label, hint, unit } = fields[key];
    const value = displayedValue(draft, key);
    const problem = errorFor(profile, draft, key);
    const detail = id + key;
    // Keep the browser's partial decimal while typing, e.g. the second zero in 0.05.
    const current = editing.current;
    const text =
      current?.key === key && Object.is(current.value, value)
        ? current.raw
        : Number.isFinite(value)
          ? String(value)
          : "";
    return (
      <label class="explore-row">
        <span>
          {t(label)}
          {(hint || problem) && (
            <small id={detail} class={problem ? "explore-invalid" : ""}>
              {problem || t(hint!)}
            </small>
          )}
        </span>
        <span class="explore-number">
          <input
            type="number"
            inputMode={bounds(profile, key).step < 1 ? "decimal" : "numeric"}
            name={key}
            aria-label={t(label)}
            aria-invalid={!!problem}
            aria-describedby={hint || problem ? detail : undefined}
            value={text}
            required
            disabled={disabled}
            {...bounds(profile, key)}
            onBlur={() => {
              editing.current = null;
            }}
            onInput={(event) => {
              const next = event.currentTarget.valueAsNumber;
              editing.current = { key, raw: event.currentTarget.value, value: next };
              change(group, { [key]: key === "target_coverage" ? next / 100 : next });
            }}
          />
          {unit && <span>{unit}</span>}
        </span>
      </label>
    );
  }
  if (section === "vla")
    return (
      <>
        <CallBudget draft={draft} profile={profile} />
        <div class="explore-limits">
          {number("max_loops")}
          {number("max_loops_per_target")}
          {number("inference_hz")}
          {number("max_duration_s")}
        </div>
        <details class="explore-preferences" ref={preferences}>
          <DisclosureSummary>
            {t("Model preferences")} · {t("Plan only")}
          </DisclosureSummary>
          <label class="explore-row explore-model">
            <span>
              {t("Preferred model")}
              <small>{t("Changing this won’t switch the deployed worker.")}</small>
            </span>
            <Select
              aria-label={t("Preferred model")}
              value={draft.vla.model}
              onChange={(event) =>
                change("vla", { model: event.currentTarget.value as Plan["vla"]["model"] })
              }
            >
              <option value="lightnav-0.5">LightNav-0.5</option>
              <option value="minicpm-robottrack">MiniCPM-RobotTrack</option>
            </Select>
          </label>
          <Preference
            title="Keep frame history"
            checked={draft.vla.preserve_history}
            onChange={(preserve_history) => change("vla", { preserve_history })}
          />
          {number("max_retries")}
        </details>
      </>
    );
  if (section === "exploration")
    return (
      <>
        <h3>{t("Room exploration")}</h3>
        <PlanNotice message="Automatic room exploration is unavailable." />
        <div class="explore-limits">
          {number("target_coverage")}
          {number("max_frontiers")}
          {number("max_no_progress_s")}
          <Preference
            title="Return to start after mapping"
            checked={draft.exploration.return_to_origin}
            onChange={(return_to_origin) => change("exploration", { return_to_origin })}
          />
        </div>
      </>
    );
  if (section === "mapping")
    return (
      <>
        <h3>ARTDECO · 3DGS</h3>
        <p class="explore-info">
          {profile.host.mapping_enabled
            ? t("The new rate applies when you next start or resume a map stream.")
            : t("3D mapping is off on this host. Saving won’t start it.")}
        </p>
        {number("stream_hz")}
        <PlanNotice message="Automatic map saving is unavailable." />
        {number("auto_save_interval_s")}
      </>
    );
  const team = draft.multi_agent;
  return (
    <>
      <h3>{t("Robot team")}</h3>
      <PlanNotice message="These preferences don’t add robots or merge live maps." />
      <Preference
        title="Plan for multiple robots"
        checked={team.enabled}
        disabled={!!errorFor(profile, draft, "max_agents")}
        onChange={(enabled) => change("multi_agent", { enabled })}
      />
      {number("max_agents", !team.enabled)}
      <Preference
        title="Share one map"
        checked={team.shared_map}
        disabled={!team.enabled}
        onChange={(shared_map) => change("multi_agent", { shared_map })}
      />
    </>
  );
}
