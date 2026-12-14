export interface ControlTrace {
  command_session_id?: string;
  intent_id: string;
  last_sequence: number;
  last_ack_sequence: number | null;
  first_adapter_ack_ms: number | null;
  first_motion_threshold_ms?: number | null;
  first_motion_sample_unix_ms?: number | null;
  host_to_adapter_ack_ms: number | null;
  command: { vx_cm_s: number; yaw_rate_rad_s: number };
  measured_shift_cm: number | null;
  measured_yaw_delta_deg: number | null;
  rejected: { code: string; message: string } | null;
}
export interface MotionObservation {
  fresh: boolean;
  source: string;
  age_s: number;
  max_age_s?: number;
  expires_host_monotonic_ms?: number;
  received_unix_ns?: number;
  session_id?: string | null;
  pose: { x_m: number; y_m: number; yaw_rad: number };
  twist: { vx_m_s: number; vy_m_s: number; yaw_rad_s: number };
}
export type CameraIdentity = { camera_id?: string; session_id?: string };

export interface State {
  mode: "synthetic" | "simulation" | "physical";
  connected: boolean;
  error?: string | null;
  camera: {
    available: boolean;
    frame_id: string | null;
    age_s: number | null;
    max_age_s: number;
    fresh: boolean;
    captured_at: string | null;
    freshness_verified: boolean;
    provenance?: CameraIdentity;
  };
  control: {
    profile?: string | null;
    profile_mismatch?: boolean;
    fault?: { code: string; at: string; message: string; remedy: string } | null;
    recovery?: {
      state: "idle" | "pending" | "checking" | "failed" | "succeeded";
      at: string | null;
      error: string | null;
    };
    enabled: boolean;
    ready: boolean;
    maintenance?: boolean;
    armed: boolean;
    owned: boolean;
    reason: string;
    challenge: string;
    challenge_issued_host_monotonic_ms?: number | null;
    command: { vx_cm_s: number; yaw_rate_rad_s: number };
    last_ack_at: string | null;
    lease_s: number;
    challenge_window_s?: number;
    continuous_drive?: boolean;
    drive_challenge_window_s?: number;
    max_forward_cm_s: number;
    max_yaw_rad_s: number;
    drive_mode?: "proportional" | "vendor_joystick";
    min_forward_cm_s?: number;
    default_forward_cm_s?: number | null;
    stop_acknowledged?: boolean;
    trace?: ControlTrace | null;
    diagnostic_connection_id?: string | null;
  };
  telemetry?: { measured_pose: MotionObservation | null; reason: string };
  simulation?: {
    backend?: string;
    method?: string;
    physical_model?: string;
    chassis_collision?: string;
    camera_model?: string;
    fault: string | null;
    readiness?: { reason: string; age_s?: number; limit_s?: number } | null;
    recovery?: {
      available: boolean;
      state: "idle" | "pending" | "checking" | "failed" | "succeeded";
      error: string | null;
    };
    backend_status?: {
      profile?: string;
      profile_key?: string;
      callback?: string;
      servo_policy?: { method?: string };
      last_rpc_timeout?: { stage: string; elapsed_s: number; limit_s: number } | null;
      last_clock_fault?: {
        ratio: number;
        sim_elapsed_s: number;
        wall_elapsed_s: number;
        minimum_ratio: number;
        maximum_ratio: number;
      } | null;
    };
    control_failure_context?: {
      sim_dt_s: number;
      joint_age_s: number;
      wall_unix_ns: number;
      maximum_step_s?: number;
    } | null;
  };
  events: { id: string; at: string; kind: string; message: string }[];
}
export interface ObjectRecord {
  id: string;
  name: string;
  created_at: string;
  gallery_revision: number;
  references: { image_sha: string; lineage?: Record<string, unknown> }[];
}
export interface Observation {
  id: string;
  assertion: string;
  station: string;
  captured_at: string;
  image_sha: string;
  mode: string;
  source: string;
  provenance: Record<string, unknown>;
}
export interface Checklist {
  id: string;
  name: string;
  rules: { object_id: string; expected_station: string }[];
}
export interface Report {
  id: string;
  created_at: string;
  mode: string;
  checklist: Checklist;
  summary: { pass: number; fail: number; unknown: number };
  findings: {
    object_name: string;
    expected_station: string;
    reference_image_sha: string;
    status: "pass" | "fail" | "unknown";
    reason: string;
    evidence: Observation[];
  }[];
}
export interface ModelSighting {
  object_id: string;
  station: string;
  captured_at: string;
  search_id: string;
  mode: string;
  evidence_views: { ordinal: number; frame: { image_sha: string; captured_at: string } }[];
}
export interface History {
  automatic_sightings?: ModelSighting[];
  observations: Observation[];
  last_seen: { last_seen: Observation | null };
}
