"""Own Object comparison in the calibrated host profile."""

from contextlib import contextmanager
from threading import Lock

from teach_and_find.errors import AssistantError
from teach_and_find.inference.vision.service import VisionService
from teach_and_find.mobile.admin.worker_process import ManagedWorker
from teach_and_find.storage import EvidenceStore


class ManagedVision(ManagedWorker):
    def __init__(self, settings, root, run):
        super().__init__(
            settings, root, run, "vision", "Object comparison",
            "teach_and_find.inference.vision.worker",
        )
        self.python = self.root / ".venv-vision/bin/python"
        self.operation = Lock()

    def unavailable_reason(self):
        if self.settings.mobile.robot_mode != "search-sim" or not self.settings.vision.enabled:
            return "Object comparison requires the enabled calibrated host profile."
        if not self.python.is_file():
            return "Prepare the CPU model environment with make vision-setup once."
        return None

    def profile(self):
        cfg = self.settings.vision
        return {"version": cfg.profile_version, "device": cfg.device}

    def environment(self):
        return {"PUPPYPI_VISION_ENABLED": "1"}

    def info(self):
        state = super().info()
        if state["last_exit"]:
            with EvidenceStore(self.settings.assistant.data_dir) as store:
                VisionService(store, self.settings).interrupt_lost_worker(**state["last_exit"])
        return state

    @contextmanager
    def admit(self, service):
        if not self.operation.acquire(blocking=False):
            raise AssistantError("VISION_WORKER_UNAVAILABLE", "Object comparison is changing state in Admin.")
        try:
            if not (service.worker(self.info()) or {}).get("alive"):
                raise AssistantError("VISION_WORKER_UNAVAILABLE", "Start Object comparison in Admin.")
            yield
        finally:
            self.operation.release()

    def manage(self, action):
        with self.operation:
            if action == "start":
                self.info()  # Settle the previous owner's job before replacing its process.
                self.start()
            else:
                self.stop()
