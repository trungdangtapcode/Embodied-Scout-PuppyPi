"""Host launch configuration for the opt-in original SAM/Cutie profile."""

from dataclasses import replace
import os
from pathlib import Path

from teach_and_find.errors import AssistantError
from teach_and_find.mobile.admin.worker_process import ManagedWorker
from teach_and_find.tracking.profile import profile_record, validate_profile


class ManagedTracking(ManagedWorker):
    def __init__(self, settings, root, run):
        super().__init__(settings, root, run, "tracking", "Tracking", "teach_and_find.tracking.worker")
        self.config = replace(settings.tracking, sources=str(self.root / settings.tracking.sources),
                              weights=str(self.root / settings.tracking.weights))

    def unavailable_reason(self):
        if not self.config.enabled:
            return "Fleet tracking is disabled in the deployment configuration."
        if self.config.device != "cpu":
            return "The admin-managed tracking profile requires CPU."
        try:
            validate_profile(self.config)
        except AssistantError as error:
            return str(error)
        if not self.python.is_file() or not os.access(self.python, os.X_OK):
            return "The tracking worker environment is missing. Run make tracking-setup once."
        # The worker verifies all pinned source revisions and file hashes on startup.
        if not Path(self.config.sources).is_dir() or not Path(self.config.weights).is_dir():
            return "The tracking source or weights directory is missing. Run make tracking-setup once."
        return None

    def profile(self):
        return profile_record(self.config)

    def environment(self):
        cfg = self.config
        return dict(PUPPYPI_TRACKING_ENABLED="1", PUPPYPI_TRACKING_DEVICE=cfg.device,
                    PUPPYPI_TRACKING_THREADS=str(cfg.threads),
                    PUPPYPI_TRACKING_CPU_LAYOUT=cfg.cpu_layout,
                    PUPPYPI_TRACKING_CPU_ENCODER=cfg.cpu_encoder,
                    PUPPYPI_TRACKING_SOURCES=cfg.sources, PUPPYPI_TRACKING_WEIGHTS=cfg.weights,
                    PUPPYPI_TRACKING_PROFILE=str(cfg.profile_version),
                    PUPPYPI_TRACKING_INITIAL_GAP_S=str(cfg.experimental_initial_gap_s),
                    PUPPYPI_TRACKING_OFFER_HZ=str(cfg.offer_hz),
                    PUPPYPI_TRACKING_SESSION_SECONDS=str(cfg.session_lifetime_s),)
