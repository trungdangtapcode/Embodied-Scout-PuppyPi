import { useEffect, useRef, useState } from "preact/hooks";
import { api } from "../../shared/api";
import { t } from "../../shared/i18n";
import type { Robot } from "../drive/useRobot";
import type { Snapshot } from "./recordings";

const captureDeadlineMs = 5000;

/** One capture acknowledgement can be pending across all tools in this console. */
export function useLiveCapture(robot: Robot, onError: (message: string) => void) {
  const [saved, setSaved] = useState<Snapshot | null>(null);
  const [pending, setPending] = useState(false);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => {
    const request = active.current;
    active.current = null;
    request?.abort();
  }, []);

  async function save() {
    const frameId = robot.displayed.current;
    if (active.current || !robot.displayedFresh || !frameId) return false;
    const request = new AbortController();
    active.current = request;
    setPending(true);
    robot.disarm();
    const deadline = setTimeout(() => request.abort(), captureDeadlineMs);
    try {
      const capture = await api<Snapshot>("/captures", {
        method: "POST",
        body: JSON.stringify({ frame_id: frameId }),
        signal: request.signal,
      });
      if (active.current !== request) return false;
      setSaved(capture);
      return true;
    } catch (error) {
      if (active.current === request) {
        onError(request.signal.aborted ? t("Capture confirmation timed out. Check Replay for the saved image.")
          : error instanceof Error ? t(error.message) : String(error));
      }
      return false;
    } finally {
      clearTimeout(deadline);
      if (active.current === request) {
        active.current = null;
        setPending(false);
      }
    }
  }

  return { saved, pending, save, dismiss: () => setSaved(null) };
}

export type LiveCapture = ReturnType<typeof useLiveCapture>;
