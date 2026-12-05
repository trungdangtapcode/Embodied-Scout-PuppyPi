"""Host lifecycle for calibrated Station Search on the local simulator."""

from teach_and_find.mobile.admin.worker_process import ManagedWorker


class ManagedSearch(ManagedWorker):
    def __init__(self, settings, root, run):
        super().__init__(settings, root, run, "search", "Station Search", "teach_and_find.search.worker")
        self.python = self.root / ".venv-vision/bin/python"

    def unavailable_reason(self):
        cfg = self.settings
        if cfg.mobile.robot_mode != "search-sim":
            return "Station Search requires the calibrated search-sim backend."
        if not cfg.search.enabled or not cfg.vision.enabled:
            return "Enable Station Search and its required learned vision profile."
        if not self.python.is_file() or not (self.root / cfg.search.anomaly_python).is_file():
            return "Prepare the original CPU environments with make vision-setup and make search-setup."
        return None

    def profile(self):
        return {"version": self.settings.search.profile_version, "device": self.settings.vision.device}

    def environment(self):
        return {
            "PUPPYPI_SEARCH_ENABLED": "1",
            "PUPPYPI_VISION_ENABLED": "1",
            "PUPPYPI_SEARCH_HOST": self.settings.search.host_url,
            "PUPPYPI_OPERATOR_TOKEN": self.settings.mobile.pairing_token,
        }

    def process_environment(self):
        env = super().process_environment()
        for name in ("PUPPYPI_SEARCH_SCENARIO", "PUPPYPI_SEARCH_SIM_SEED", "PUPPYPI_SEARCH_APPEARANCE_SEED"):
            env.pop(name, None)
        return env
