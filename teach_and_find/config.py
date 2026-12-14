"""Centralized operational defaults and hardware bounds for PuppyPi Standard."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class CameraSettings:
    """Vendor camera_info.yaml intrinsics; physical-kit calibration is unverified."""

    width: int = 640
    height: int = 480
    fx: float = 473.4506985
    fy: float = 474.2169451
    cx: float = 323.5512181
    cy: float = 238.6016133
    dist_coeffs: tuple[float, ...] = (
        -0.0274963,
        -0.0005352,
        -0.0058998,
        -0.0034231,
        -0.0355929,
    )
    camera_height_m: float = 0.145
    default_pitch_rad: float = math.radians(-10.0)


@dataclass(frozen=True)
class PuppyMotionLimits:
    """Conservative command bounds informed by vendor source; hardware unverified."""

    # VelocityFun requires |x| <= 35 cm/s and y == 0; VelocityMoveFun allows y != 0.
    max_vx_cm_s: float = 14.0
    max_vy_cm_s: float = 8.0
    max_yaw_rate_rad_s: float = math.radians(30.0)
    # PoseFun requires |roll| <= 31 deg, |pitch| <= 31 deg, yaw == 0, height in [-15, -5] cm.
    min_pitch_rad: float = math.radians(-28.0)
    max_pitch_rad: float = math.radians(15.0)
    stand_height_cm: float = -10.0
    stand_x_shift_cm: float = -0.5
    # Conservative vendor-style gait parameters; stability is not hardware verified.
    gait_overlap_s: float = 0.20
    gait_swing_s: float = 0.18
    gait_clearance_s: float = 0.05
    gait_z_clearance_cm: float = 4.2


@dataclass(frozen=True)
class AprilTagSettings:
    """Station fiducial marker settings (tag36h11)."""

    family: str = "tag36h11"
    # Printed station tags should be 0.10m (10cm) instead of stock 0.033m tags
    # for reliable pose estimation up to 2.2m on a 640x480 camera.
    station_tag_size_m: float = 0.10
    stock_tag_size_m: float = 0.033
    standoff_distance_m: float = 0.82
    verify_distance_m: float = 0.46
    lost_tag_timeout_steps: int = 4


@dataclass(frozen=True)
class PerceptionSettings:
    """Encoder and few-shot object memory settings loaded from environment."""

    encoder_backend: str = field(
        default_factory=lambda: os.getenv(
            "TEACH_FIND_ENCODER_BACKEND", "spatial_appearance"
        )
    )
    torch_hub_repo: str = field(
        default_factory=lambda: os.getenv("TEACH_FIND_TORCH_HUB_REPO", "")
    )
    torch_hub_model: str = field(
        default_factory=lambda: os.getenv("TEACH_FIND_TORCH_HUB_MODEL", "")
    )
    device: str = field(default_factory=lambda: os.getenv("TEACH_FIND_DEVICE", "cpu"))
    crop_size: int = 96
    min_proposal_area_px: int = 550
    max_proposals_per_frame: int = 6
    # Single-view cosine similarity threshold for candidate triggering
    candidate_trigger_threshold: float = 0.60
    single_view_confirm_threshold: float = 0.74
    distractor_margin_weight: float = 0.35


@dataclass(frozen=True)
class VerificationSettings:
    """Active View Verification (IEVE-inspired sequential log-odds parameters)."""

    confirm_log_odds: float = (
        2.10  # Authored sigmoid-score threshold, not a calibrated posterior.
    )
    reject_log_odds: float = (
        -1.20
    )  # Authored rejection threshold; not a calibrated posterior.
    max_verification_views: int = 4
    min_distinct_angles_for_confirm: int = 2
    min_angle_separation_deg: float = 22.0
    arc_angles_deg: tuple[float, ...] = (0.0, -60.0, 60.0, -38.0)
    similarity_midpoint: float = 0.72
    margin_midpoint: float = 0.08
    likelihood_temperature: float = 0.095


@dataclass(frozen=True)
class PlannerSettings:
    """Active Search Planner utility weights S(z) = alpha*P(z) - beta*D(z) + gamma*U(z)."""

    alpha_prior: float = 1.35
    beta_travel_cost: float = 0.45
    gamma_info_gain: float = 0.40
    # Detection probability when visiting a station that truly holds the target
    station_detection_recall: float = 0.90
    prior_dirichlet_smoothing: float = 0.35


@dataclass(frozen=True)
class Ros2TopicSettings:
    """ROS 2 Humble topics matching Hiwonder PuppyPi Standard."""

    image_topic: str = field(
        default_factory=lambda: os.getenv("PUPPYPI_IMAGE_TOPIC", "/image_raw")
    )
    velocity_topic: str = "/puppy_control/velocity"
    velocity_move_topic: str = "/puppy_control/velocity_move"
    pose_topic: str = "/puppy_control/pose"
    gait_topic: str = "/puppy_control/gait"
    imu_topic: str = "/ros_robot_controller/imu_raw"
    go_home_service: str = "/puppy_control/go_home"


@dataclass(frozen=True)
class EdgeRelaySettings:
    """Offboard Wi-Fi TCP relay defaults loaded from environment."""

    host: str = field(
        default_factory=lambda: os.getenv("PUPPYPI_RELAY_HOST", "127.0.0.1")
    )
    port: int = field(
        default_factory=lambda: int(os.getenv("PUPPYPI_RELAY_PORT", "18765"))
    )
    command_port: int | None = None
    unix_socket: str | None = None
    command_unix_socket: str | None = None
    expected_robot_id: str | None = None
    control_profile: str | None = None
    jpeg_quality: int = 85
    socket_timeout_s: float = 2.0
    watchdog_timeout_s: float = 0.30


WONDERPI_NORMAL = "ros1_wonderpi_normal_v1"
WONDERPI_FORWARD_CM_S = 16.0
WONDERPI_YAW_RAD_S = 0.52


@dataclass(frozen=True)
class AssistantSettings:
    """Persistent operator workflows and uncalibrated evidence-quality gates."""

    data_dir: str = field(
        default_factory=lambda: os.getenv("TEACH_FIND_DATA_DIR", "data/assistant")
    )
    evidence_wal: bool = field(
        default_factory=lambda: os.getenv("PUPPYPI_EVIDENCE_WAL", "0") == "1"
    )
    encoder_revision: str = field(
        default_factory=lambda: os.getenv("TEACH_FIND_ENCODER_REVISION", "")
    )
    minimum_quality: float = 0.60
    minimum_visibility: float = 0.80
    inspection_max_age_s: float = 300.0
    history_limit: int = 100
    demo_output_dir: str = "runs/assistant-demo"


# Original puppy.py velocity callback selected by each SDK profile. The
# joystick profile reproduces the vendor manual-control path
# (remote_control_joystick.py publishes to /puppy_control/velocity/autogait).
VENDOR_SDK_CALLBACKS = {
    "stand-slow": "VelocityFun",
    "stand-fast": "VelocityFun",
    "joystick-autogait": "VelocityAutogaitFun",
}


@dataclass(frozen=True)
class VendorSdkSettings:
    """Explicit optional CPU compatibility experiment; not a native SDK port."""

    tools_dir: str = ".toolchains/puppypi-vendor-sdk"
    lock_path: str = "configs/vendor-sdk-runtime.lock.json"
    sdk_path: str = ".upstream/puppypi-device-20261112/noetic/files/home/ubuntu/software/puppypi_control/HiwonderPuppy.so"
    sdk_sha256: str = "00d6c7b31d7e9e1dd688f945d0f550b80a71479382afff384fa2f6c5cac4ff12"
    driver_sha256: str = "eb706f48115e51be034ada9a29fe77e6b46b506d8dacf0eaed39f5890cd7950d"
    driver_dir: str = ".upstream/puppypi-device-20261112/noetic/files/home/ubuntu/puppypi/src/puppy_control/scripts"
    run_dir: str = "runs/vendor-sdk"
    cpu_limit: float = 2.0
    memory_limit: str = "768m"
    timeout_s: float = 40.0
    active_output_max_age_s: float = .08
    profile: str = field(default_factory=lambda: os.getenv("PUPPYPI_SDK_PROFILE", "joystick-autogait"))
    # Original joystick envelope (robot-backup remote_control_joystick.py:51,
    # 89-90, 184-187): forward/back speed 5..25 cm/s starting at 15; turns use a
    # fixed +/-20 deg/s. Lower speeds are outside every vendor client.
    joystick_forward_min_cm_s: float = 5.0
    joystick_forward_default_cm_s: float = 15.0
    joystick_forward_max_cm_s: float = 25.0
    joystick_yaw_rad_s: float = math.radians(20.0)
    # A runtime scheduling setting for the QEMU compatibility process.
    joystick_python_switch_s: float = .001
    # Real board pulse limits: setThreshold calls in servo_controller.py and the
    # 500..2500 us default in pwm_servo_control.py (robot backup).
    servo_board_dir: str = ".upstream/puppypi-device-20261112/noetic/files/home/ubuntu/software/puppypi_control"
    servo_controller_sha256: str = "88fed926be902d6716017984bbf8028f0fa5a05fa6b889038c5ca76e352714c9"
    pwm_servo_control_sha256: str = "c810be865a1e18793f0f0ec5189b6992ce28d59d373341a135f6995b2fd3e74a"


@dataclass(frozen=True)
class MobileSettings:
    """Local operator console; hardware access must be explicitly selected."""

    host: str = "127.0.0.1"
    static_dir: str = field(default_factory=lambda: os.getenv("PUPPYPI_APP_STATIC_DIR", ""))
    port: int = 8080
    robot_mode: str = "mock"
    allow_physical_motion: bool = False
    continuous_drive: bool = False
    pairing_token: str = field(
        default_factory=lambda: os.getenv("PUPPYPI_OPERATOR_TOKEN", "")
    )
    session_lifetime_s: float = field(
        default_factory=lambda: int(os.getenv("PUPPYPI_OPERATOR_SESSION_SECONDS", "28800"))
    )
    command_lease_s: float = 0.45
    control_challenge_s: float = 0.45
    control_tick_s: float = 0.08
    frame_poll_s: float = 0.20
    transport_timeout_s: float = 0.25
    frame_buffer_size: int = 12
    max_frame_age_s: float = 1.0
    manual_speed_cm_s: float = 6.0
    # "proportional" scales both axes; "vendor_joystick" mirrors the original
    # joystick: forward magnitude zero or >= manual_forward_min_cm_s, turn -1/0/1.
    drive_mode: str = "proportional"
    manual_forward_min_cm_s: float = 0.0
    manual_forward_default_cm_s: float | None = None
    manual_pitch_rad: float | None = None
    manual_yaw_rate_rad_s: float = math.radians(20.0)
    max_upload_bytes: int = 4 * 1024 * 1024
    max_image_pixels: int = 8_000_000
    max_request_bytes: int = 6 * 1024 * 1024
    jpeg_quality: int = 80
    event_limit: int = 100
    control_trace_capacity: int = 128
    control_observation_capacity: int = 1024
    diagnostic_motion_stale_s: float = 0.5
    diagnostic_shift_threshold_m: float = 0.003
    diagnostic_yaw_threshold_rad: float = math.radians(1)
    recording_period_s: float = 0.2
    recording_max_seconds: float = 180.0
    recording_max_samples: int = 1200
    recording_max_sessions: int = 32
    recording_max_bytes: int = 256 * 1024 * 1024
    recording_event_capacity: int = 256
    observer_max_bytes: int = 1024 * 1024
    observer_max_pixels: int = 1280 * 720
    observer_expiry_s: float = 5.0


def telemetry_archive_bytes() -> int:
    size = int(os.getenv("PUPPYPI_TELEMETRY_ARCHIVE_BYTES") or 64 * 1024 * 1024)
    if not 1024 * 1024 <= size <= 64 * 1024 * 1024:
        raise ValueError("Telemetry archive quota must be between 1 and 64 MiB.")
    return size


@dataclass(frozen=True)
class TelemetrySettings:
    enabled: bool = field(default_factory=lambda: os.getenv("PUPPYPI_TELEMETRY_ENABLED", "1") == "1")
    period_s: float = 0.25
    resource_period_s: float = 1.0
    lock_timeout_s: float = 0.003
    queue_capacity: int = 4096
    queue_max_bytes: int = 8 * 1024 * 1024
    live_pending_capacity: int = 32
    live_capacity: int = 1000
    live_max_bytes: int = 4 * 1024 * 1024
    batch_size: int = 64
    max_item_bytes: int = 256 * 1024
    max_image_bytes: int = 1024 * 1024
    max_bytes: int = field(default_factory=telemetry_archive_bytes)
    database_max_bytes: int = 96 * 1024 * 1024
    max_sessions: int = 32
    max_processes: int = 16
    max_export_bytes: int = 16 * 1024 * 1024
    max_export_records: int = 10000


@dataclass(frozen=True)
class RoomSettings:
    """Bounded room-memory reads and optional scene-analysis output."""

    timeline_limit: int = 100
    query_evidence_limit: int = 5000
    recent_query_limit: int = 8
    matches_per_proposal: int = 3
    maximum_query_days: float = 365.0


@dataclass(frozen=True)
class MemorySettings:
    """Opt-in recorded-memory inference; no substitute backend."""

    enabled: bool = field(
        default_factory=lambda: os.getenv("PUPPYPI_MEMORY_ENABLED", "0") == "1"
    )
    model: str = field(
        default_factory=lambda: os.getenv("PUPPYPI_MEMORY_MODEL", "gpt-6-luna")
    )
    upstream_path: str = field(
        default_factory=lambda: os.getenv(
            "PUPPYPI_MIND_PALACE_PATH", ".upstream/mind-palace"
        )
    )
    upstream_revision: str = "b59be261f9508c3a355a8afa0d495eeba0417d68"
    reasoning_effort: str = "none"
    request_timeout_s: float = 60.0
    job_timeout_s: float = 300.0
    max_calls: int = 24
    global_call_budget_file: str = field(
        default_factory=lambda: os.getenv("PUPPYPI_MEMORY_BUDGET_FILE", "")
    )
    global_call_budget: int = field(
        default_factory=lambda: int(os.getenv("PUPPYPI_MEMORY_GLOBAL_CALL_BUDGET", "0"))
    )
    max_output_tokens: int = 1024
    max_snapshot_captures: int = 24
    max_inspected_views: int = 8
    heartbeat_s: float = 2.0
    worker_stale_s: float = 15.0
    polling_s: float = 0.25
    history_limit: int = 30


@dataclass(frozen=True)
class VisionSettings:
    """Required YOLOE + DINOv2 + ByteTrack CPU profile; no substitution."""

    enabled: bool = field(
        default_factory=lambda: os.getenv("PUPPYPI_VISION_ENABLED", "0") == "1"
    )
    upstream_path: str = field(
        default_factory=lambda: os.getenv("PUPPYPI_YOLOE_PATH", ".upstream/yoloe")
    )
    checkpoint: str = field(
        default_factory=lambda: os.getenv(
            "PUPPYPI_YOLOE_CHECKPOINT", "data/models/yoloe/yoloe-v8s-seg.pt"
        )
    )
    upstream_revision: str = "40cd606cabdbe2b566d6f14a6b162c89206e9a1b"
    checkpoint_sha256: str = (
        "ac2b90ed23011495a3e86d89caeb3432a15129cac8d849ba121293c8fc1e0536"
    )
    checkpoint_revision: str = "b584da188a198a2e6aa0e013d3fef6d55b212603"
    model: str = "yoloe-v8s-seg"
    profile_version: int = 2
    descriptor_model: str = "dinov2_vits14"
    descriptor_source: str = field(
        default_factory=lambda: os.getenv("PUPPYPI_DINOV2_PATH", ".upstream/dinov2")
    )
    descriptor_checkpoint: str = field(
        default_factory=lambda: os.getenv(
            "PUPPYPI_DINOV2_CHECKPOINT", "data/models/dinov2/dinov2_vits14_pretrain.pth"
        )
    )
    descriptor_revision: str = "7764ea0f912e53c92e82eb78a2a1631e92725fc8"
    descriptor_sha256: str = (
        "b938bf1bc15cd2ec0feacfe3a1bb553fe8ea9ca46a7e1d8d00217f29aef60cd9"
    )
    descriptor_batch_size: int = 8
    # Explicitly custom, hand-selected development policy; not calibrated.
    reference_similarity_threshold: float = 0.80
    reference_margin_threshold: float = 0.05
    device: str = "cpu"
    torch_threads: int = 2
    image_size: int = 640
    score_threshold: float = 0.20
    tile_size: int = 320
    reference_size: int = 200
    max_objects: int = 8
    max_references: int = 6
    max_frames: int = 12
    max_frame_gap_s: float = 1.0
    job_timeout_s: float = 120.0
    heartbeat_s: float = 2.0
    worker_stale_s: float = 15.0
    polling_s: float = 0.25
    history_limit: int = 20
    track_high_thresh: float = 0.25
    track_low_thresh: float = 0.10
    new_track_thresh: float = 0.25
    track_buffer: int = 30
    match_thresh: float = 0.80
    fuse_score: bool = True


@dataclass(frozen=True)
class TrackingSettings:
    """Opt-in original SAM/Cutie sessions; capture and control stay independent."""

    enabled: bool = field(
        default_factory=lambda: os.getenv("PUPPYPI_TRACKING_ENABLED", "0") == "1"
    )
    sources: str = field(
        default_factory=lambda: os.getenv(
            "PUPPYPI_TRACKING_SOURCES", ".upstream/tracking"
        )
    )
    weights: str = field(
        default_factory=lambda: os.getenv(
            "PUPPYPI_TRACKING_WEIGHTS", "data/models/tracking"
        )
    )
    device: str = field(
        default_factory=lambda: os.getenv("PUPPYPI_TRACKING_DEVICE", "cpu")
    )
    threads: int = field(
        default_factory=lambda: int(os.getenv("PUPPYPI_TRACKING_THREADS", "8"))
    )
    cpu_layout: str = field(
        default_factory=lambda: os.getenv("PUPPYPI_TRACKING_CPU_LAYOUT", "recorded")
    )
    cpu_encoder: str = field(
        default_factory=lambda: os.getenv("PUPPYPI_TRACKING_CPU_ENCODER", "eager")
    )
    profile_version: int = field(
        default_factory=lambda: int(os.getenv("PUPPYPI_TRACKING_PROFILE", "2"))
    )
    experimental_initial_gap_s: float = field(
        default_factory=lambda: float(os.getenv("PUPPYPI_TRACKING_INITIAL_GAP_S", "0"))
    )
    offer_hz: float = field(
        default_factory=lambda: float(os.getenv("PUPPYPI_TRACKING_OFFER_HZ", "5"))
    )
    admission_schedule: str = field(
        default_factory=lambda: os.getenv(
            "PUPPYPI_TRACKING_ADMISSION_SCHEDULE", "minimum_interval"
        )
    )
    polling_s: float = 0.04
    ui_poll_s: float = 0.25
    frame_limit: int = 60
    producer_capacity: int = 1
    anchor_lifetime_s: float = 10.0
    session_lifetime_s: float = field(
        default_factory=lambda: float(os.getenv("PUPPYPI_TRACKING_SESSION_SECONDS", "300"))
    )
    owner_lease_s: float = 15.0
    max_frame_gap_s: float = 0.6
    max_result_age_s: float = 1.0
    max_catchup_s: float = 10.0
    empty_grace_s: float = 0.6
    evidence_limit_bytes: int = 512 * 1024 * 1024
    heartbeat_s: float = 1.0
    worker_stale_s: float = 6.0
    cuda_budget_mib: int = field(
        default_factory=lambda: int(os.getenv("PUPPYPI_TRACKING_CUDA_BUDGET_MIB", "768"))
    )


@dataclass(frozen=True)
class EnrollmentSettings:
    """Explicit original SAM-only image registration, independent of tracking."""

    enabled: bool = field(default_factory=lambda: os.getenv("PUPPYPI_ENROLLMENT_ENABLED", "0") == "1")
    source: str = field(default_factory=lambda: os.getenv("PUPPYPI_ENROLLMENT_SOURCE", ".upstream/enrollment-sam2"))
    checkpoint: str = field(default_factory=lambda: os.getenv("PUPPYPI_ENROLLMENT_CHECKPOINT", "data/models/tracking/sam2.1_hiera_tiny.pt"))
    device: str = field(default_factory=lambda: os.getenv("PUPPYPI_ENROLLMENT_DEVICE", "cpu"))
    threads: int = 4
    cuda_budget_mib: int = 768
    max_views: int = 8
    max_points: int = 32
    max_edit_vertices: int = 2048
    max_brush_radius: int = 128
    edit_timeout_s: float = 2.0
    idle_s: float = 1800.0
    evidence_bytes: int = 64 * 1024 * 1024
    storage_bytes: int = 256 * 1024 * 1024
    max_drafts: int = 32
    max_revisions: int = 256
    max_images: int = 32
    job_timeout_s: float = 30.0
    heartbeat_s: float = 1.0
    worker_stale_s: float = 6.0
    polling_s: float = 0.05
    profile: str = "sam21_image_registration_v1"


@dataclass(frozen=True)
class SearchSettings:
    """Explicit optional learned verification and known-map simulator profile."""

    enabled: bool = field(
        default_factory=lambda: os.getenv("PUPPYPI_SEARCH_ENABLED", "0") == "1"
    )
    robotics_source: str = field(
        default_factory=lambda: os.getenv(
            "PUPPYPI_ROBOTICS_SOURCE", ".upstream/PythonRobotics"
        )
    )
    lightglue_source: str = field(
        default_factory=lambda: os.getenv(
            "PUPPYPI_LIGHTGLUE_SOURCE", ".upstream/LightGlue"
        )
    )
    weights: str = field(
        default_factory=lambda: os.getenv(
            "PUPPYPI_SEARCH_WEIGHTS", "data/models/search/hub/checkpoints"
        )
    )
    host_url: str = field(
        default_factory=lambda: os.getenv(
            "PUPPYPI_SEARCH_HOST", "http://127.0.0.1:8080"
        )
    )
    profile_version: int = 4
    anomaly_source: str = field(
        default_factory=lambda: os.getenv(
            "PUPPYPI_ANOMALY_SOURCE", ".upstream/AnomalyDINO"
        )
    )
    anomaly_python: str = field(
        default_factory=lambda: os.getenv(
            "PUPPYPI_ANOMALY_PYTHON", ".venv-anomaly/bin/python"
        )
    )
    anomaly_resolution: int = 672
    anomaly_timeout_s: float = 120.0
    anomaly_calibration: str = field(
        default_factory=lambda: os.getenv(
            "PUPPYPI_ANOMALY_CALIBRATION",
            "docs/research/2026-11-02-identity-fix/development-fit.json",
        )
    )
    anomaly_calibration_sha256: str = (
        "2823f598f07dac41d2cb7d426a14222781e5077b702c8c5bb2ac0aa9d533ba30"
    )
    max_inspection_views: int = field(
        default_factory=lambda: int(os.getenv("PUPPYPI_SEARCH_VIEW_BUDGET", "4"))
    )
    # Keep closed until the frozen policy passes its documented quality gate.
    # Configuration is not inference or quality evidence.
    quality_qualified: bool = field(
        default_factory=lambda: os.getenv("PUPPYPI_SEARCH_QUALITY_QUALIFIED") == "1"
    )
    qualification_file: str = field(
        default_factory=lambda: os.getenv(
            "PUPPYPI_SEARCH_QUALIFICATION",
            "docs/research/2026-11-02-identity-fix/qualification.json",
        )
    )
    footprint_radius_m: float = 0.12
    grid_resolution_m: float = 0.05
    position_gain: float = 0.8
    bearing_gain: float = 2.0
    heading_gain: float = 0.0
    goal_position_tolerance_m: float = 0.055
    goal_yaw_tolerance_deg: float = 5.0
    goal_drift_tolerance_m: float = 0.12
    settle_s: float = 0.4
    intent_lifetime_s: float = 0.25
    navigation_timeout_s: float = 180.0
    pose_max_age_s: float = 0.6
    pose_ransac_error_px: float = 2.0
    pose_min_corner_inlier_fraction: float = 0.75
    pose_max_reprojection_rmse_px: float = 1.5
    keypoints: int = 512
    resize: int = 256
    min_inliers: int = 8
    min_inlier_ratio: float = 0.6
    min_coverage: float = 0.12
    geometry_error_px: float = 3.0
    geometry_confidence: float = 0.995
    geometry_iterations: int = 2000
    geometry_seed: int = 0
    geometry_lo_sample_size: int = 50
    geometry_lo_iterations: int = 10
    min_view_baseline_m: float = 0.20
    association_radius_m: float = 0.15


@dataclass(frozen=True)
class SearchSimSettings:
    """Renderer-only fixture inputs; never serialized into inference jobs."""

    scenario: str = field(
        default_factory=lambda: os.getenv("PUPPYPI_SEARCH_SCENARIO", "target")
    )
    appearance_seed: int = field(
        default_factory=lambda: int(os.getenv("PUPPYPI_SEARCH_APPEARANCE_SEED", "0"))
    )
    seed: int = field(
        default_factory=lambda: int(os.getenv("PUPPYPI_SEARCH_SIM_SEED", "0"))
    )


@dataclass(frozen=True)
class PhoneSessionSettings:
    """Local simulator hosting; AI and paid inference stay explicitly opt-in."""

    port: int = 18080
    data_dir: str = "data/phone-console"
    run_dir: str = "runs/phone"
    startup_timeout_s: float = 90.0
    health_timeout_s: float = 20.0
    shutdown_timeout_s: float = 10.0
    tunnel_protocol: str = "http2"
    tunnel_ip_version: str = "4"
    scenario: str = "target"
    scene_seed: int = 30404
    appearance_seed: int = 100003


@dataclass(frozen=True)
class GazeboSettings:
    """Original SDK simulation by default; custom KDL requires explicit selection."""

    diagnostic_model_name: str = "puppy"
    backend: str = "hiwonder_sdk_qemu_v1"
    vendor_sdk_socket: str = "/session/vendor-sdk.sock"
    vendor_sdk_sha256: str = VendorSdkSettings().sdk_sha256
    vendor_sdk_driver_sha256: str = VendorSdkSettings().driver_sha256
    vendor_sdk_profile: str = field(default_factory=lambda: VendorSdkSettings().profile)
    vendor_sdk_callback: str = field(default_factory=lambda: VENDOR_SDK_CALLBACKS[VendorSdkSettings().profile])
    # "puppypi_published_specs_v1" applies robot_runtime/puppypi_sim/physical_model
    # (published mass/servo specs); "vendor_cad_v1" keeps the vendor CAD inertials.
    physical_model: str = "puppypi_published_specs_v1"
    calibration_candidate: dict | None = None
    vendor_sdk_board_sha256: str = VendorSdkSettings().pwm_servo_control_sha256
    vendor_sdk_servo_policy: str = "original_sdk_output_and_board_setPulse_v1"
    vendor_sdk_io_timeout_s: float = .05
    vendor_sdk_target_max_age_s: float = .08
    vendor_sdk_recovery_settle_s: float = 3.0
    profile: str = "hiwonder_vm_gazebo_classic_v1"
    observation_experiments: bool = False
    registration_enabled: bool = False
    registration_data_dir: str = "data/gazebo-registration"
    scene: str = "furnished_room_v1"
    source_dir: str = "robot_runtime/vendor/puppy_description"
    run_dir: str = field(default_factory=lambda: os.getenv("SCOUT_GAZEBO_RUN_DIR", "runs/gazebo"))
    image: str = field(default_factory=lambda: os.getenv("SCOUT_GAZEBO_RUNTIME_IMAGE", "puppypi-gazebo-runtime:v1"))
    relay_port: int = 18767
    relay_max_clients: int = 8
    relay_client_timeout_s: float = 2.0
    app_port: int = 18081
    cpu_limit: float = 8.0
    cpu_period_us: int | None = None
    software_render_threads: int = 2
    memory_limit: str = "4g"
    control_period_s: float = 0.02
    maximum_step_s: float = 0.08
    feedback_timeout_s: float = 0.20
    command_lease_s: float = 0.30
    overlap_s: float = 0.20
    swing_s: float = 0.30
    foot_clearance_m: float = 0.012
    maximum_forward_m_s: float = 0.06
    maximum_yaw_rad_s: float = 0.60
    manual_speed_cm_s: float = 3.6
    manual_yaw_rad_s: float = 0.21
    yaw_stride_gain: float = 4.0
    nominal_hip_rad: float = 0.80
    nominal_knee_rad: float = 0.0
    neutral_pitch_rad: float = 0.0
    joint_rate_rad_s: float = 1.5
    joint_ready_tolerance_rad: float = 0.04
    ik_tolerance_m: float = 0.000001
    ik_iterations: int = 500
    stream_jpeg_quality: int = 80
    camera_model: str = "pi_backup_brown_v1"
    camera_hz: float = 10.0
    camera_drop_every: int = 0
    camera_width: int = 960
    camera_height: int = 720
    camera_horizontal_fov_rad: float = 1.20
    # Place the virtual pinhole just outside the front face of the vendor camera mesh.
    camera_lens_offset_m: float = 0.0005
    camera_clip_near_m: float = 0.001
    camera_max_age_s: float = 0.50
    startup_timeout_s: float = 90.0
    startup_rpc_timeout_s: float = 5.0


def exploration_defaults(stream_hz: float = 4.0) -> dict:
    """Operator-editable planning preferences. No deployment or motion authority."""
    return {
        "exploration": {
            "max_duration_s": 600, "target_coverage": 0.95, "max_frontiers": 50,
            "max_no_progress_s": 30, "return_to_origin": True,
        },
        "vla": {
            "model": "lightnav-0.5", "max_loops": 500, "max_loops_per_target": 30,
            "inference_hz": 2.0, "preserve_history": True, "max_retries": 3,
        },
        "mapping": {
            "backend": "artdeco", "stream_hz": stream_hz, "auto_save_interval_s": 30,
        },
        "multi_agent": {"enabled": True, "max_agents": 2, "shared_map": True},
    }


@dataclass(frozen=True)
class WaypointSettings:
    """Explicit manual-query probes; no captioning or model-generated actuation."""

    enabled: bool = field(default_factory=lambda: os.getenv("PUPPYPI_WAYPOINT_ENABLED", "0") == "1")
    actuation_enabled: bool = field(default_factory=lambda: os.getenv("PUPPYPI_WAYPOINT_ACTUATION_ENABLED", "0") == "1")
    backend: str = field(default_factory=lambda: os.getenv("PUPPYPI_WAYPOINT_BACKEND", "minicpm"))
    worker_url: str = field(default_factory=lambda: os.getenv("PUPPYPI_WAYPOINT_URL", "http://127.0.0.1:18881"))
    tracking_worker_url: str = field(default_factory=lambda: os.getenv("PUPPYPI_WAYPOINT_TRACKING_URL", ""))
    source_dir: str = field(default_factory=lambda: os.getenv("PUPPYPI_WAYPOINT_SOURCE", ".upstream/follow-minicpm-robot"))
    model_dir: str = field(default_factory=lambda: os.getenv("PUPPYPI_WAYPOINT_MODEL_DIR", "data/models/manual-waypoints"))
    startup_file: str = field(default_factory=lambda: os.getenv("PUPPYPI_WAYPOINT_STARTUP", "runs/waypoint-worker/startup.json"))
    # Original mixed planner plus FP32 vision: metadata arithmetic, not a peak.
    nominal_weight_bytes: int = 2730688876
    # Conservative experiment admission reserve, not a measured requirement.
    runtime_reserve_bytes: int = 512 * 1024 * 1024
    request_timeout_s: float = 30.0
    max_image_bytes: int = 2 * 1024 * 1024
    max_response_bytes: int = 1024 * 1024
    retained_jobs: int = 8


@dataclass(frozen=True)
class WorldModelSettings:
    """Opt-in ARTDECO Unified World 3DGS mapping worker configuration."""

    enabled: bool = field(default_factory=lambda: os.getenv("PUPPYPI_WORLD_MODEL_ENABLED", "0") == "1")
    worker_url: str = field(default_factory=lambda: os.getenv("PUPPYPI_WORLD_MODEL_URL", "http://127.0.0.1:18575"))
    default_agent_id: str = field(default_factory=lambda: os.getenv("PUPPYPI_WORLD_MODEL_AGENT_ID", "puppypi_1"))
    calib_width: int = field(default_factory=lambda: int(os.getenv("PUPPYPI_WORLD_MODEL_WIDTH", "912")))
    calib_height: int = field(default_factory=lambda: int(os.getenv("PUPPYPI_WORLD_MODEL_HEIGHT", "684")))
    calib_fx: float = field(default_factory=lambda: float(os.getenv("PUPPYPI_WORLD_MODEL_FX", "506.4528380271505")))
    calib_fy: float = field(default_factory=lambda: float(os.getenv("PUPPYPI_WORLD_MODEL_FY", "506.4528380271505")))
    calib_cx: float = field(default_factory=lambda: float(os.getenv("PUPPYPI_WORLD_MODEL_CX", "456.5")))
    calib_cy: float = field(default_factory=lambda: float(os.getenv("PUPPYPI_WORLD_MODEL_CY", "342.5")))
    stream_hz: float = field(default_factory=lambda: float(os.getenv("PUPPYPI_WORLD_MODEL_STREAM_HZ", "4.0")))
    request_timeout_s: float = 30.0
    max_response_bytes: int = 8 * 1024 * 1024


@dataclass(frozen=True)
class Settings:
    """Top-level configuration bundle."""

    camera: CameraSettings = field(default_factory=CameraSettings)
    motion: PuppyMotionLimits = field(default_factory=PuppyMotionLimits)
    apriltag: AprilTagSettings = field(default_factory=AprilTagSettings)
    perception: PerceptionSettings = field(default_factory=PerceptionSettings)
    verification: VerificationSettings = field(default_factory=VerificationSettings)
    planner: PlannerSettings = field(default_factory=PlannerSettings)
    ros2: Ros2TopicSettings = field(default_factory=Ros2TopicSettings)
    edge_relay: EdgeRelaySettings = field(default_factory=EdgeRelaySettings)
    assistant: AssistantSettings = field(default_factory=AssistantSettings)
    mobile: MobileSettings = field(default_factory=MobileSettings)
    telemetry: TelemetrySettings = field(default_factory=TelemetrySettings)
    room: RoomSettings = field(default_factory=RoomSettings)
    memory: MemorySettings = field(default_factory=MemorySettings)
    vision: VisionSettings = field(default_factory=VisionSettings)
    tracking: TrackingSettings = field(default_factory=TrackingSettings)
    enrollment: EnrollmentSettings = field(default_factory=EnrollmentSettings)
    search: SearchSettings = field(default_factory=SearchSettings)
    search_sim: SearchSimSettings = field(default_factory=SearchSimSettings)
    phone: PhoneSessionSettings = field(default_factory=PhoneSessionSettings)
    gazebo: GazeboSettings = field(default_factory=GazeboSettings)
    waypoints: WaypointSettings = field(default_factory=WaypointSettings)
    world_model: WorldModelSettings = field(default_factory=WorldModelSettings)
