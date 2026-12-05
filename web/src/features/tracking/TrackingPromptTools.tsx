import { CircleMinus, CirclePlus, RectangleHorizontal, X } from "lucide-preact";
import { DisclosureSummary } from "../../shared/UIControls";
import { t } from "../../shared/i18n";
import { trackingMaskUrl, type TrackingPromptTool, type TrackingSession } from "./trackingTypes";

const tools = [
  ["point", "Add point", CirclePlus],
  ["exclude", "Exclude area", CircleMinus],
  ["box", "Draw box", RectangleHorizontal],
] as const;

export function TrackingPromptTools({
  box,
  tool,
  enabled,
  preview,
  candidate,
  onTool,
  onBox,
  onReset,
  onCandidate,
}: {
  box: number[] | null;
  tool: TrackingPromptTool;
  enabled: boolean;
  preview: TrackingSession["preview"];
  candidate: number;
  onTool: (tool: TrackingPromptTool) => void;
  onBox: (box: number[]) => void;
  onReset: () => void;
  onCandidate: (index: number) => void;
}) {
  return (
    <>
      {preview && (
        <div class="tracking-previews">
          {preview.candidates.map((mask, index) => (
            <button
              class={`tracking-preview ${candidate === index ? "selected" : ""}`}
              aria-label={`${t("Mask candidate")} ${index + 1}`}
              aria-pressed={candidate === index}
              onClick={() => onCandidate(index)}
            >
              <img
                src={trackingMaskUrl(mask.mask_sha)}
                alt={`${t("Actual SAM mask")} ${index + 1}`}
              />
              <span>
                {t("Model mask quality")}: {mask.model_mask_quality_score.toFixed(3)}
              </span>
            </button>
          ))}
        </div>
      )}
      <div class="tracking-tools">
        {tools.map(([id, name, Icon]) => (
          <button
            class="button secondary"
            aria-pressed={tool === id}
            disabled={!enabled}
            onClick={() => onTool(id)}
          >
            <Icon size={18} aria-hidden="true" />
            {t(name)}
          </button>
        ))}
        <button class="button secondary" disabled={!enabled} onClick={onReset}>
          <X size={16} />
          {t("Reset prompt")}
        </button>
      </div>
      <details>
        <DisclosureSummary>{t("Keyboard box input")}</DisclosureSummary>
        <div class="tracking-box-input">
          {["Left", "Top", "Right", "Bottom"].map((name, i) => (
            <label>
              {t(name)}
              <input
                aria-label={t(`Target box ${name.toLowerCase()}`)}
                disabled={!enabled}
                type="number"
                min="0"
                step="1"
                value={box?.[i] ?? ""}
                onInput={(event) => {
                  const next = box ? [...box] : [0, 0, 0, 0];
                  next[i] = Number(event.currentTarget.value);
                  onBox(next);
                }}
              />
            </label>
          ))}
        </div>
      </details>
    </>
  );
}
