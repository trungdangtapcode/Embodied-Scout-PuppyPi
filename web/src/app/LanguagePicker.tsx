import { Select } from "../shared/UIControls";
import { t, type Locale } from "../shared/i18n";

export function LanguagePicker({ value, onChange }: { value: Locale; onChange: (value: Locale) => void }) {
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
