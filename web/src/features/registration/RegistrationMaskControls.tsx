import { Brush, Eraser, Hand, Lasso, Sparkles } from "lucide-preact";
import { t } from "../../shared/i18n";
import { registrationBlob } from "./registrationApi";
import type { RegistrationFlow } from "./useRegistration";

export function RegistrationMaskControls({
  flow,
  children,
}: {
  flow: RegistrationFlow;
  children?: preact.ComponentChildren;
}) {
  const {
    editingMask,
    setEditingMask,
    result,
    selected,
    candidate,
    image,
    busy,
    working,
    canApprove,
  } = flow;
  return (
    <section class="mask-controls">
      <div class="registration-adjust" aria-label={t("Selection method")}>
        <button aria-pressed={!editingMask} disabled={busy} onClick={() => setEditingMask(false)}>
          {t("SAM prompts")}
        </button>
        <button
          aria-pressed={editingMask}
          disabled={busy || !selected || working}
          onClick={() => setEditingMask(true)}
        >
          {t("Edit mask")}
        </button>
      </div>
      <div class="mask-controls-body">
        {!editingMask ? (
          <>
            {children}
            {result && image && (
              <>
                <div class="registration-candidates" aria-label={t("Mask alternatives")}>
                  {result.candidates.map((mask, index) => (
                    <button
                      aria-label={t("Mask {number}", { number: index + 1 })}
                      aria-pressed={candidate === index}
                      onClick={() => flow.chooseCandidate(index)}
                      disabled={busy}
                    >
                      <svg viewBox={`0 0 ${image.width} ${image.height}`} aria-hidden="true">
                        <image
                          href={registrationBlob(image.canonical_sha)}
                          width={image.width}
                          height={image.height}
                        />
                        <defs>
                          <mask id={`candidate-preview-${index}`} style={{ maskType: "luminance" }}>
                            <image
                              href={registrationBlob(mask.mask_sha)}
                              width={image.width}
                              height={image.height}
                            />
                          </mask>
                        </defs>
                        <rect
                          width={image.width}
                          height={image.height}
                          mask={`url(#candidate-preview-${index})`}
                          class="registration-mask"
                        />
                      </svg>
                      <span>{t("Mask {number}", { number: index + 1 })}</span>
                      <small>
                        {mask.model_mask_quality_score === null
                          ? t("Operator edit")
                          : mask.model_mask_quality_score.toFixed(3)}
                      </small>
                    </button>
                  ))}
                </div>
                {!flow.manualMask && (
                  <p class="registration-disclosure">
                    {t(
                      "Scores estimate mask quality, not identity or accuracy. Highest score is recommended.",
                    )}
                  </p>
                )}
                <div class="mask-method-actions">
                  <button
                    class="button secondary"
                    disabled={!canApprove || !flow.modelReady || flow.manualMask}
                    aria-pressed={flow.refining}
                    onClick={flow.beginRefinement}
                  >
                    {t(flow.refining ? "Refining selected mask" : "Refine this mask")}
                  </button>
                  <button
                    class="button secondary"
                    disabled={busy || working || !flow.modelReady}
                    onClick={flow.showAlternatives}
                  >
                    {t("Show alternatives")}
                  </button>
                </div>
                {flow.refining && (
                  <p>{t("Add points or adjust the box. SAM uses this mask's original logits.")}</p>
                )}
              </>
            )}
          </>
        ) : (
          <>
            <div class="registration-tools mask-edit-tools">
              {(
                [
                  ["lasso", "Lasso", Lasso],
                  ["brush", "Brush add", Brush],
                  ["erase", "Brush erase", Eraser],
                  ["wand", "Color Wand", Sparkles],
                  ["move", "Move", Hand],
                ] as const
              ).map(([value, label, Icon]) => (
                <button
                  aria-pressed={flow.editTool === value}
                  disabled={busy}
                  onClick={() => flow.setEditTool(value)}
                >
                  <Icon size={18} />
                  {t(label)}
                </button>
              ))}
            </div>
            {(flow.editTool === "lasso" || flow.editTool === "wand") && (
              <div class="registration-adjust" aria-label={t("Edit operation")}>
                {(
                  ["add", "subtract", ...(flow.editTool === "lasso" ? ["replace"] : [])] as const
                ).map((mode) => (
                  <button
                    aria-pressed={
                      flow.editMode === mode ||
                      (flow.editTool === "wand" && mode === "add" && flow.editMode === "replace")
                    }
                    disabled={busy}
                    onClick={() => flow.setEditMode(mode as "add" | "subtract" | "replace")}
                  >
                    {t(mode === "add" ? "Add" : mode === "subtract" ? "Subtract" : "Replace")}
                  </button>
                ))}
              </div>
            )}
            {(flow.editTool === "brush" || flow.editTool === "erase") && (
              <label class="mask-slider">
                {t("Brush radius")} <output>{flow.brushRadius} px</output>
                <input
                  type="range"
                  min="1"
                  max="128"
                  value={flow.brushRadius}
                  disabled={busy}
                  onInput={(e) => flow.setBrushRadius(Number(e.currentTarget.value))}
                />
              </label>
            )}
            {flow.editTool === "wand" && (
              <label class="mask-slider">
                {t("RGB tolerance")} <output>{flow.wandTolerance}</output>
                <input
                  type="range"
                  min="0"
                  max="255"
                  value={flow.wandTolerance}
                  disabled={busy}
                  onInput={(e) => flow.setWandTolerance(Number(e.currentTarget.value))}
                />
              </label>
            )}
            <p class="registration-gesture-hint">
              {t(
                flow.editTool === "move"
                  ? "Drag to move. Pinch or double-tap to zoom."
                  : flow.editTool === "lasso"
                    ? "Draw a closed outline, then Apply. Two fingers move or zoom."
                    : flow.editTool === "wand"
                      ? "Tap a color region, adjust tolerance, then Apply."
                      : "Draw a stroke, then Apply. Radius uses original image pixels.",
              )}
            </p>
            <p class="registration-disclosure">
              {t(
                flow.editTool === "wand"
                  ? "Color Wand uses OpenCV fixed-range flood fill. It can spill into similar colors."
                  : "Lasso and brush are operator edits, not SAM inference.",
              )}
            </p>
          </>
        )}
      </div>
      <p class="registration-disclosure">
        {t(
          editingMask && flow.editPoints.length
            ? "Unapplied operator edit. Apply or cancel before approval."
            : flow.manualMask
              ? "Operator-edited mask. Original SAM output and edits are retained."
              : "SAM 2.1 selects the region. You supply the object identity.",
        )}
      </p>
    </section>
  );
}
