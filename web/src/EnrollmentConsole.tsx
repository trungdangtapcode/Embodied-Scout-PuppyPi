import { useEffect, useRef } from "preact/hooks";
import {
  ArrowLeft,
  Camera,
  Check,
  CircleMinus,
  CirclePlus,
  LoaderCircle,
  RectangleHorizontal,
  Square,
  Trash2,
  Undo2,
} from "lucide-preact";
import { when } from "./api";
import { t } from "./i18n";
import { Checkbox } from "./UIControls";
import { registrationBlob } from "./registrationApi";
import { useRegistration, type RegistrationProps } from "./useRegistration";
import { RegistrationSelection } from "./RegistrationSelection";
import "./enrollment.css";
export type { AppendTarget } from "./registrationApi";
export function EnrollmentConsole(props: RegistrationProps) {
  const { robot, target, onClose } = props;
  const flow = useRegistration(props);
  const {
    overview,
    draft,
    phase,
    setPhase,
    prompt,
    tool,
    setTool,
    candidate,
    name,
    setName,
    sameObject,
    setSameObject,
    busy,
    error,
    close,
    sendPrompt,
    image,
    job,
    selectionError,
    result,
    selected,
    bbox,
    working,
    canApprove,
    canConfirmCrop,
    cropKey,
    chooseCandidate,
    reviewMask,
    refineSelection,
    markCropLoaded,
    reset,
    approve,
    remove,
    save,
    clearDiscarded,
    captureFrame,
  } = flow;
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = dialog.current!;
    element.showModal();
    const old = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      element.close();
      document.body.style.overflow = old;
    };
  }, []);
  return (
    <dialog
      ref={dialog}
      class="registration-dialog"
      aria-label={t("Register object from camera")}
      onCancel={(event) => {
        event.preventDefault();
        close();
      }}
    >
      <header class="registration-header">
        <button
          class="button secondary"
          aria-label={t("Pause and close registration")}
          disabled={busy}
          onClick={() => close()}
        >
          <ArrowLeft size={18} />
          <span>{t("Back")}</span>
        </button>
        <strong>{t(target ? "Add reference views" : "Register object")}</strong>
        <span class="registration-step">
          {t(
            phase === "acquire"
              ? "Freeze"
              : phase === "select"
                ? "Select"
                : phase === "crop"
                  ? "Review crop"
                  : phase === "saved"
                    ? "Registered"
                    : "Name and save",
          )}
        </span>
        <button class="button danger" onClick={() => robot.stop()}>
          <Square size={18} />
          {t("STOP")}
        </button>
      </header>
      {(error || selectionError) && (
        <div class="registration-error" role="alert">
          {error || `${selectionError!.code}: ${selectionError!.message}`}
        </div>
      )}
      <main class="registration-main">
        <section class="registration-image-area">
          {phase === "acquire" && (
            <img src={robot.paintedImage?.url} alt={t("Live registration camera")} />
          )}
          {phase === "select" && (
            <div class="registration-canvas-tools">
              {" "}
              <div class="registration-adjust">
                <button
                  aria-label={t("Undo point")}
                  disabled={busy || !prompt.points.length}
                  onClick={() =>
                    sendPrompt({
                      ...prompt,
                      points: prompt.points.slice(0, -1),
                      labels: prompt.labels.slice(0, -1),
                    })
                  }
                >
                  <Undo2 size={18} />
                  {t("Undo")}
                </button>
                <button disabled={busy || (!prompt.points.length && !prompt.box)} onClick={reset}>
                  {t("Reset selection")}
                </button>
              </div>
              <button class="button secondary" disabled={busy} onClick={() => setPhase("acquire")}>
                {t("Retake frame")}
              </button>
            </div>
          )}
          {phase === "select" && <RegistrationSelection flow={flow} />}
          {phase === "crop" && image && bbox && (
            <svg
              viewBox={`${bbox[0]} ${bbox[1]} ${bbox[2] - bbox[0]} ${bbox[3] - bbox[1]}`}
              role="img"
              aria-label={t("Reference crop preview")}
            >
              <image
                key={cropKey}
                href={registrationBlob(image.canonical_sha)}
                width={image.width}
                height={image.height}
                onLoad={() => markCropLoaded(cropKey)}
                onError={() => flow.setError(t("Reference crop failed to load."))}
              />
            </svg>
          )}
          {(phase === "review" || phase === "saved") && (
            <div class="registration-gallery">
              {draft?.views.map((view) => (
                <figure>
                  <img
                    src={registrationBlob(view.crop_sha)}
                    alt={t("Approved reference {number}", { number: view.ordinal + 1 })}
                  />
                  <figcaption>{t("View {number}", { number: view.ordinal + 1 })}</figcaption>
                  {phase !== "saved" && (
                    <button
                      disabled={busy}
                      aria-label={t("Remove view {number}", { number: view.ordinal + 1 })}
                      onClick={() => remove(view.ordinal)}
                    >
                      <Trash2 size={16} />
                      {t("Remove")}
                    </button>
                  )}
                </figure>
              ))}
            </div>
          )}
          {phase === "select" && image && (
            <div class="registration-image-caption">
              {t("Frozen image")} · {when(image.captured_at)} · {image.width}×{image.height}
            </div>
          )}
        </section>
        <aside class="registration-panel">
          {!overview?.enabled && !busy ? (
            <p role="status">
              {t("Camera registration is disabled. Start the registration-enabled host.")}
            </p>
          ) : (
            <>
              {phase === "acquire" && (
                <>
                  <h2>{t("Frame the object")}</h2>
                  <p>{t("Freeze the image you can see, then select the object.")}</p>
                  <button
                    class="button primary"
                    disabled={busy || !draft || !robot.displayedFresh || !overview?.worker?.alive}
                    onClick={captureFrame}
                  >
                    <Camera size={18} />
                    {t("Freeze frame")}
                  </button>
                  {!overview?.worker?.alive && (
                    <p role="status">
                      {overview?.worker?.error?.message ||
                        t("SAM selection worker unavailable. No substitute is used.")}
                    </p>
                  )}
                  {!!draft?.views.length && (
                    <button class="button secondary" onClick={() => setPhase("review")}>
                      {t("Review saved views")}
                    </button>
                  )}
                </>
              )}
              {phase === "select" && (
                <>
                  <h2>{t("Select the object")}</h2>
                  <div class="registration-tools">
                    {(
                      [
                        ["box", "Box", RectangleHorizontal],
                        ["include", "Include", CirclePlus],
                        ["exclude", "Exclude", CircleMinus],
                      ] as const
                    ).map(([value, label, Icon]) => (
                      <button
                        aria-pressed={tool === value}
                        disabled={busy}
                        onClick={() => setTool(value)}
                      >
                        <Icon size={18} />
                        {t(label)}
                      </button>
                    ))}
                  </div>
                  {working && (
                    <p role="status">
                      <LoaderCircle class="spin" size={16} />
                      {t("SAM is selecting…")}
                    </p>
                  )}
                  {!!result && (
                    <div class="registration-candidates" aria-label={t("Mask alternatives")}>
                      {result.candidates.map((c, index) => (
                        <button
                          aria-pressed={candidate === index}
                          onClick={() => chooseCandidate(index)}
                        >
                          {t("Mask {number}", { number: index + 1 })}
                        </button>
                      ))}
                    </div>
                  )}
                  <p class="registration-disclosure">
                    {t("SAM 2.1 selects the region. You supply the object identity.")}
                  </p>
                  <button class="button primary" disabled={!canApprove} onClick={reviewMask}>
                    <Check size={18} />
                    {t("Use this mask")}
                  </button>
                </>
              )}
              {phase === "crop" && (
                <>
                  <h2>{t("Review reference crop")}</h2>
                  <p>
                    {t(
                      "The original colors and background inside this crop are retained. The model mask is saved separately.",
                    )}
                  </p>
                  <button class="button primary" disabled={!canConfirmCrop} onClick={approve}>
                    <Check size={18} />
                    {t("Confirm this view")}
                  </button>
                  <button class="button secondary" disabled={busy} onClick={refineSelection}>
                    {t("Refine selection")}
                  </button>
                </>
              )}
              {phase === "review" && (
                <form
                  class="registration-review"
                  onSubmit={(event) => {
                    event.preventDefault();
                    save();
                  }}
                >
                  <div class="registration-review-fields">
                    <label>
                      {t("Object name")}
                      <input
                        value={name}
                        maxLength={120}
                        required
                        disabled={!!target || busy}
                        onInput={(event) => setName(event.currentTarget.value)}
                      />
                    </label>
                    <label class="registration-confirm">
                      <Checkbox
                        checked={sameObject}
                        onChange={(event) => setSameObject(event.currentTarget.checked)}
                      />
                      <span>{t("These views show the same intended object.")}</span>
                    </label>
                    <p class="registration-disclosure">
                      {t("References registered here do not qualify recognition accuracy.")}
                    </p>
                  </div>
                  <div class="registration-save-actions">
                    <button
                      type="button"
                      class="button secondary"
                      disabled={busy || (draft?.views.length ?? 0) >= 8}
                      onClick={() => setPhase("acquire")}
                    >
                      {t("Add another view")}
                    </button>
                    <button
                      type="submit"
                      class="button primary"
                      disabled={busy || !sameObject || !name.trim() || !draft?.views.length}
                    >
                      {busy ? <LoaderCircle class="spin" size={18} /> : <Check size={18} />}{" "}
                      {t("Save to library")}
                    </button>
                  </div>
                </form>
              )}
              {phase === "saved" && (
                <>
                  <h2>{t("Registered")}</h2>
                  <p>
                    {t(
                      "{count} reference views saved with source images, masks and approval history.",
                      { count: draft?.views.length ?? 0 },
                    )}
                  </p>
                  <p>{t("Recognition quality remains unqualified for these references.")}</p>
                  <button class="button primary" onClick={onClose}>
                    {t("Open library")}
                  </button>
                </>
              )}
              {busy && !draft && (
                <p role="status">
                  <LoaderCircle class="spin" size={18} />
                  {t("Preparing registration…")}
                </p>
              )}
            </>
          )}
        </aside>
      </main>
      <footer class="registration-footer">
        {!!overview?.discarded_count && (
          <button disabled={busy} onClick={clearDiscarded}>
            {t("Clear discarded drafts")}
          </button>
        )}
        <span>
          {t("{count} approved views", { count: draft?.views.length ?? 0 })} ·{" "}
          {t("Identity and view grouping: operator")}
        </span>
        {draft?.status !== "saved" && (
          <button disabled={busy || !draft} onClick={() => close(true)}>
            <Trash2 size={16} />
            {t("Discard draft")}
          </button>
        )}
      </footer>
    </dialog>
  );
}
