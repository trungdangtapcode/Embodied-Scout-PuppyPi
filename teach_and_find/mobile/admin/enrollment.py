"""Host launch configuration for the original CPU SAM registration worker."""

from dataclasses import replace
import os

from teach_and_find.mobile.admin.worker_process import ManagedWorker
from teach_and_find.registration.service import profile


class ManagedEnrollment(ManagedWorker):
    def __init__(self, settings, root, run):
        super().__init__(settings, root, run, "enrollment", "Registration", "teach_and_find.registration.worker")
        self.running_settings = replace(
            settings, enrollment=replace(
                settings.enrollment, enabled=True,
                source=str(self.root / settings.enrollment.source),
                checkpoint=str(self.root / settings.enrollment.checkpoint),
            ),
        )

    def unavailable_reason(self):
        cfg = self.running_settings.enrollment
        if cfg.device != "cpu":
            return "The admin-managed registration profile requires CPU."
        if not self.python.is_file() or not os.access(self.python, os.X_OK):
            return "The registration worker environment is missing. Run make enrollment-setup once."
        if not (self.root / cfg.source / "sam2/sam2_image_predictor.py").is_file() or not (
            self.root / cfg.checkpoint
        ).is_file():
            return "The original SAM source or checkpoint is missing. Run make enrollment-setup once."
        return None

    def profile(self):
        return profile(self.running_settings.enrollment)

    def environment(self):
        cfg = self.running_settings.enrollment
        return dict(PUPPYPI_ENROLLMENT_ENABLED="1", PUPPYPI_ENROLLMENT_DEVICE=cfg.device,
                    PUPPYPI_ENROLLMENT_SOURCE=cfg.source, PUPPYPI_ENROLLMENT_CHECKPOINT=cfg.checkpoint)

    def effective(self):
        info = self.info()
        if info["pid"] and not info["stopping"]:
            return self.running_settings, info["pid"], info["profile"]
        return self.settings, None, None
