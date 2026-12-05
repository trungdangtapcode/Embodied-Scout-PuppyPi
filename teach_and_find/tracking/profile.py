"""Versioned operational profiles; no model or transport dependencies."""

from dataclasses import asdict
import math
from pathlib import Path

from teach_and_find.errors import AssistantError


POLICIES = {
    2: "bounded_bootstrap_then_latest_pending_v2",
    3: "approved_anchor_then_latest_v3_experimental",
}
INTERLEAVED_CPU_LAYOUT = "channels_last_interleaved"
FIXED_ADMISSION_SLOTS = "fixed_slots"
FROZEN_CPU_ENCODER = "jit_frozen"


def validate_profile(cfg):
    if type(cfg.threads) is not int or cfg.threads <= 0:
        raise AssistantError("TRACKING_PROFILE_INVALID", "Torch threads must be a positive integer.")
    if type(cfg.cuda_budget_mib) is not int or cfg.cuda_budget_mib <= 0:
        raise AssistantError("TRACKING_PROFILE_INVALID", "CUDA allocator budget must be a positive integer in MiB.")
    if cfg.cpu_layout not in ("recorded", INTERLEAVED_CPU_LAYOUT):
        raise AssistantError("TRACKING_PROFILE_INVALID", "Unknown tracking storage layout.")
    if cfg.cpu_layout == INTERLEAVED_CPU_LAYOUT and cfg.device != "cpu":
        raise AssistantError("TRACKING_PROFILE_INVALID", "The experimental storage layout requires CPU.")
    if cfg.cpu_encoder not in ("eager", FROZEN_CPU_ENCODER):
        raise AssistantError("TRACKING_PROFILE_INVALID", "Unknown tracking encoder mode.")
    if cfg.cpu_encoder == FROZEN_CPU_ENCODER and cfg.device != "cpu":
        raise AssistantError("TRACKING_PROFILE_INVALID", "The frozen tracking encoder requires CPU.")
    if cfg.profile_version not in POLICIES:
        raise AssistantError(
            "TRACKING_PROFILE_UNSUPPORTED", "Unknown tracking profile."
        )
    if cfg.admission_schedule not in ("minimum_interval", FIXED_ADMISSION_SLOTS):
        raise AssistantError("TRACKING_PROFILE_INVALID", "Unknown camera admission schedule.")
    if cfg.admission_schedule == FIXED_ADMISSION_SLOTS and (
        cfg.profile_version != 3 or cfg.offer_hz not in (5, 6)
    ):
        raise AssistantError(
            "TRACKING_PROFILE_INVALID",
            "The experimental fixed-slot schedule requires profile 3 at 5 or 6 Hz.",
        )
    if cfg.profile_version == 3 and not (
        math.isfinite(cfg.experimental_initial_gap_s)
        and 0 < cfg.experimental_initial_gap_s <= cfg.anchor_lifetime_s
    ):
        raise AssistantError(
            "TRACKING_EXPERIMENT_REQUIRED",
            "Profile 3 requires an explicit experimental initial gap within the anchor lifetime; quality is unqualified.",
        )
    if cfg.profile_version == 2 and cfg.experimental_initial_gap_s != 0:
        raise AssistantError(
            "TRACKING_PROFILE_INVALID", "Initial handoff gap requires profile 3."
        )


def profile_record(cfg):
    validate_profile(cfg)
    return canonical_profile(asdict(cfg))


def canonical_profile(record):
    """Paths identify the same checkout; model loading still verifies source hashes.

    Omit optional defaults so older profile records remain readable as saved.
    """
    result = dict(record)
    for key in ("sources", "weights"):
        if key in result:
            result[key] = str(Path(result[key]).resolve())
    if (
        result.get("profile_version") == 2
        and result.get("experimental_initial_gap_s", 0) == 0
    ):
        result.pop("experimental_initial_gap_s", None)
    if result.get("cpu_layout") == "recorded":
        result.pop("cpu_layout")
    if result.get("cpu_encoder") == "eager":
        result.pop("cpu_encoder")
    if result.get("admission_schedule") == "minimum_interval":
        result.pop("admission_schedule")
    return result
