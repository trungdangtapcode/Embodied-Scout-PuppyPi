import { apiPath } from "../../shared/api";
import type { CameraIdentity } from "../../shared/types";
export type TrackingPromptTool = "point" | "exclude" | "box";
export type TrackingFrame = {
  frame_id: string;
  image_sha: string;
  width: number;
  height: number;
  capture_unix_ms: number;
  captured_at: string;
  provenance?: CameraIdentity;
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
  frame_gap?: {
    reason: "no_pending_source" | "bootstrap_gap" | "source_gap" | "capture_order";
    observed_s: number | null;
    limit_s: number;
  } | null;
  result_age?: {
    stage: "before_commit" | "after_commit";
    observed_s: number;
    limit_s: number;
  } | null;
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
  worker: {
    alive: boolean;
    status: string;
    startup_failure?: { code: string; message: string };
  } | null;
  sessions: TrackingSession[];
};
export type DisplayObservation = TrackingObservation & { receivedAt: number; requestMs: number };
export const trackingMaskUrl = (sha: string) => apiPath(`/tracking/masks/${encodeURIComponent(sha)}`);
