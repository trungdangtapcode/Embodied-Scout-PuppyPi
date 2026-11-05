export type TrackingFrame = {
  frame_id: string;
  image_sha: string;
  width: number;
  height: number;
  capture_unix_ms: number;
  captured_at: string;
};
export type TrackingObservation = TrackingFrame & {
  sequence: number;
  generation: number;
  mask_sha: string;
  step_s: number;
  display_age_s: number;
  stale: boolean;
  observation_state: string;
  xyxy?: [number, number, number, number] | null;
  foreground_pixels?: number;
};
export type TrackingSession = {
  profile_version: number;
  temporal_contract: {
    initial_gap_s: number | null;
    steady_gap_s: number;
    max_result_age_s: number;
    quality_qualified: boolean;
  };
  presentationTiming?: { receivedAt: number; requestMs: number };
  id: string;
  revision: number;
  generation: number;
  status: string;
  error_code: string | null;
  anchor: TrackingFrame;
  dropped_frames: number;
  preview: null | {
    selected: number;
    elapsed_s: number;
    candidates: { mask_sha: string; model_mask_quality_score: number; foreground_pixels: number }[];
  };
  stream: null | {
    phase: string;
    pending: number;
    peak_live_pending: number;
    producer_replacements: number;
    pending_replacements: number;
    skipped_frames: number;
    duplicate_source_frames?: number;
  };
  latest: TrackingObservation | null;
  observations: TrackingObservation[];
};
export type TrackingOverview = {
  profile_version: number;
  enabled: boolean;
  device: string;
  offer_hz: number;
  worker: { alive: boolean; status: string } | null;
  sessions: TrackingSession[];
};
export type DisplayObservation = TrackingObservation & { receivedAt: number; requestMs: number };
export const trackingMaskUrl = (sha: string) => `/api/tracking/masks/${encodeURIComponent(sha)}`;
