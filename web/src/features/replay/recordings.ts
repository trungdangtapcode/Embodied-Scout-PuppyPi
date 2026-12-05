import { useEffect, useRef } from "preact/hooks";
import { usePolledSnapshot } from "../../shared/usePolledSnapshot";
import type { RecordingCommand } from "./useRecordingCommand";

export type Snapshot = { id: string; frame_id: string; captured_at: string };
export type Recording = {
  id: string;
  kind: string;
  started_at: string;
  status: string;
  reason: string | null;
  dropped_events: number;
};
type RecordOverview = {
  sessions: Recording[];
  active_id: string | null;
  can_finish_active: boolean;
  finalizing: boolean;
  error: string | null;
  used_bytes: number;
  max_bytes: number;
  max_seconds: number;
  sample_period_s: number;
};

export const recordingReadDeadlineMs = 5000;

export function useRecordings({ registerReadback }: RecordingCommand) {
  const { snapshot: data, error, refreshing, refresh } = usePolledSnapshot<RecordOverview>("/recordings", {
    intervalMs: 1000, timeoutMs: recordingReadDeadlineMs, pauseWhenHidden: true,
    timeoutMessage: "Recording list timed out. Retrying…",
  });
  const latest = useRef(refresh);
  latest.current = refresh;
  useEffect(() => registerReadback(() => latest.current()), [registerReadback]);
  return { data, error, refreshing };
}
