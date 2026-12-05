import { Select } from "../shared/UIControls";
import { t } from "../shared/i18n";

export function WorkspaceTabs<T extends string>({
  label,
  options,
  value,
  onChange,
  compact = false,
}: {
  label: string;
  options: ReadonlyArray<readonly [T, string]>;
  value: T;
  onChange: (value: T) => void;
  compact?: boolean;
}) {
  return (
    <div
      class={`workspace-tabs${compact ? " workspace-tabs-responsive" : ""}`}
      role="group"
      aria-label={label}
    >
      {options.map(([id, name]) => (
        <button key={id} aria-pressed={value === id} onClick={() => onChange(id)}>
          {t(name)}
        </button>
      ))}
      {compact && (
        <Select
          class="workspace-tools-picker"
          aria-label={label}
          value={value}
          onChange={(event) => {
            const selected = options.find(([id]) => id === event.currentTarget.value);
            if (selected) onChange(selected[0]);
          }}
        >
          {options.map(([id, name]) => (
            <option key={id} value={id}>
              {t(name)}
            </option>
          ))}
        </Select>
      )}
    </div>
  );
}
