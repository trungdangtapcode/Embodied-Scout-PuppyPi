import { useLayoutEffect, useRef } from "preact/hooks";
import { Camera, Image } from "lucide-preact";
import { t } from "../../shared/i18n";
import { Modal } from "../../shared/Modal";
import type { Robot } from "../drive/useRobot";
import { CameraTools } from "./CameraTools";
import type { Snapshot } from "./recordings";
import type { LiveCapture } from "./useLiveCapture";
import type { RecordingCommand } from "./useRecordingCommand";
import "./capture-feedback.css";

export function CameraToolsButton({ saved, onOpen }: { saved: boolean; onOpen: () => void }) {
  return (
    <>
      <span class="saved-capture-status" id="saved-capture-status" role="status">
        {saved ? t("Saved capture") : ""}
      </span>
      <button
        type="button"
        class={`source-button camera-tools-button${saved ? " has-saved-capture" : ""}`}
        aria-label={t("Camera tools")}
        aria-describedby={saved ? "saved-capture-status" : undefined}
        title={t(saved ? "Saved capture" : "Camera tools")}
        onClick={onOpen}
      >
        {saved ? <Image size={18} /> : <Camera size={18} />}
      </button>
    </>
  );
}

export function CameraToolsDialog({
  robot, capture, recording, onClose, onError, onMemory, onRegister,
}: {
  robot: Robot;
  capture: LiveCapture;
  recording: RecordingCommand;
  onClose: () => void;
  onError: (message: string) => void;
  onMemory: (source: Snapshot) => void;
  onRegister: (source?: Snapshot) => void;
}) {
  const mounted = useRef(false);
  useLayoutEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  const source = capture.saved;
  return (
    <Modal title={t("Camera tools")} onClose={onClose}>
      <CameraTools
        robot={robot}
        capture={capture}
        recording={recording}
        onSaved={() => { if (mounted.current) onClose(); }}
        onError={onError}
        onRegister={onRegister}
      />
      {source && (
        <>
          <p class="saved-capture-source">{t("Saved capture")}: {source.frame_id}</p>
          <div class="saved-capture-actions">
            <button type="button" class="button secondary" onClick={() => { onClose(); onMemory(source); }}>
              {t("Use capture in memory")}
            </button>
            <button type="button" class="button secondary" onClick={() => onRegister(source)}>
              {t("Register object from capture")}
            </button>
            <button type="button" class="button secondary" onClick={() => { capture.dismiss(); onClose(); }}>
              {t("Dismiss capture")}
            </button>
          </div>
        </>
      )}
    </Modal>
  );
}
