"""Versioned operational profiles; no model or transport dependencies."""

from dataclasses import asdict
import math
from pathlib import Path

from teach_and_find.errors import AssistantError


POLICIES = {
    2: "bounded_bootstrap_then_latest_pending_v2",
    3: "approved_anchor_then_latest_v3_experimental",
}


def validate_profile(cfg):
    if type(cfg.cuda_budget_mib) is not int or cfg.cuda_budget_mib <= 0:
        raise AssistantError("TRACKING_PROFILE_INVALID", "CUDA allocator budget must be a positive integer in MiB.")
    if cfg.profile_version not in POLICIES:
        raise AssistantError(
            "TRACKING_PROFILE_UNSUPPORTED", "Unknown tracking profile."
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

    V2 records predate the v3-only field. Do not rewrite or upgrade those records.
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
    return result
