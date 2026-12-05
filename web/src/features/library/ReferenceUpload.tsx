import { Check, LoaderCircle, Upload } from "lucide-preact";
import { useEffect, useRef, useState } from "preact/hooks";
import { api } from "../../shared/api";
import { t } from "../../shared/i18n";
import { Modal } from "../../shared/Modal";
import "./reference-upload.css";

export function ReferenceUpload({
  open,
  onClose,
  onSaved,
}: {
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
}) {
  const inFlight = useRef(false);
  const [pending, setPending] = useState(false);

  async function upload(form: FormData): Promise<boolean> {
    if (inFlight.current) return false;
    inFlight.current = true;
    setPending(true);
    try {
      await api("/objects", { method: "POST", body: form });
      onSaved();
      return true;
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  }

  return open ? <UploadDialog upload={upload} pending={pending} onClose={onClose} /> : null;
}

function UploadDialog({
  upload,
  pending,
  onClose,
}: {
  upload: (form: FormData) => Promise<boolean>;
  pending: boolean;
  onClose: () => void;
}) {
  const active = useRef(true);
  const [error, setError] = useState("");
  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
    };
  }, []);

  function dismiss() {
    active.current = false;
    onClose();
  }

  async function save(form: FormData) {
    setError("");
    try {
      const saved = await upload(form);
      if (active.current && saved) dismiss();
    } catch (reason) {
      if (active.current) {
        setError(reason instanceof Error ? t(reason.message) : t("Unable to complete the action."));
      }
    }
  }

  return (
    <Modal className="reference-upload-dialog" title={t("Upload reference images")} onClose={dismiss}>
      <p class="muted">
        {t("Use 1–8 tightly cropped views. PNG/JPEG, up to 4 MB each and 6 MB per request.")}
      </p>
      <form
        class="reference-upload"
        onSubmit={(event) => {
          event.preventDefault();
          void save(new FormData(event.currentTarget));
        }}
      >
        <label>
          {t("Object name")}
          <input
            name="name"
            required
            maxLength={120}
            placeholder={t("For example: Blue tool case")}
          />
        </label>
        <label class="upload-field">
          <Upload size={24} />
          <span>{t("Choose reference images")}</span>
          <input name="files" type="file" accept="image/png,image/jpeg" multiple required />
        </label>
        {error && (
          <p class="notice-inline" role="alert">
            {error}
          </p>
        )}
        <button class="button primary wide" disabled={pending}>
          {pending ? <LoaderCircle class="spin" size={18} /> : <Check size={18} />}{" "}
          {t("Save to library")}
        </button>
      </form>
    </Modal>
  );
}
