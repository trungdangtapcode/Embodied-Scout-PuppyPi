import { useState } from "preact/hooks";
import { Camera, Maximize, Circle, Square } from "lucide-preact";
import { t } from "../../shared/i18n";
import type { Robot } from "../drive/useRobot";
import { useRecordings } from "./recordings";
import type { LiveCapture } from "./useLiveCapture";
import type { RecordingCommand } from "./useRecordingCommand";

export function CameraTools({
  robot,
  capture,
  recording,
  onSaved,
  onError,
  onRegister,
}: {
  robot: Robot;
  capture: LiveCapture;
  recording: RecordingCommand;
  onSaved?: () => void;
  onError: (s: string) => void;
  onRegister?: () => void;
}) {
  const { data, error, refreshing } = useRecordings(recording);
  const [fullscreenPending, setFullscreenPending] = useState(false);
  const activeId = data?.active_id ?? null;
  const recordingByAnotherOperator = !!activeId && data?.can_finish_active === false;
  const finalizing = data?.finalizing || recording.pending === "stop";
  const recordAction = recording.pending === "start" ? "Starting recording…"
    : finalizing ? "Finalizing recording"
    : recordingByAnotherOperator ? "Recording by another operator"
    : activeId ? "Finish recording" : "Record session";
  const recordingLocked = fullscreenPending || capture.pending || !data || !!error || refreshing ||
    !!recording.pending || finalizing || (!!activeId && data?.can_finish_active !== true);
  const fullscreen = async () => {
    setFullscreenPending(true);
    try {
      robot.disarm();
      if (document.fullscreenElement) await document.exitFullscreen();
      else if (document.documentElement.requestFullscreen)
        await document.documentElement.requestFullscreen();
      else throw new Error(t("Fullscreen is unavailable in this browser."));
    } catch (e) {
      onError(e instanceof Error ? t(e.message) : String(e));
    } finally {
      setFullscreenPending(false);
    }
  };
  return (
    <div class="camera-tools" aria-label={t("Camera tools")}>
      {onRegister && (
        <button onClick={onRegister}>
          <Camera size={16} />
          {t("Register object")}
        </button>
      )}
      <button
        disabled={fullscreenPending || !!recording.pending || capture.pending || !robot.displayedFresh}
        onClick={async () => { if (await capture.save()) onSaved?.(); }}
      >
        <Camera size={16} />
        {t(capture.pending ? "Saving capture…" : "Capture")}
      </button>
      <button
        disabled={recordingLocked}
        aria-pressed={!!activeId && !finalizing}
        onClick={() => void recording.toggle(activeId)}
      >
        {activeId || finalizing ? <Square size={16} /> : <Circle size={16} />} {t(recordAction)}
      </button>
      <button disabled={fullscreenPending} onClick={() => void fullscreen()}>
        <Maximize size={16} />
        {t("Fullscreen")}
      </button>
      {(error || data?.error) && <small role="alert">{t(error || data?.error || "")}</small>}
    </div>
  );
}
