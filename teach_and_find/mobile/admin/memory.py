"""Launch the pinned recorded-memory consumer in its host environment."""

from pathlib import Path

from teach_and_find.mobile.admin.worker_process import ManagedWorker


class ManagedMemory(ManagedWorker):
    def __init__(self, settings, root, run):
        super().__init__(
            settings, root, run, "memory", "Mind Palace",
            "teach_and_find.inference.recorded_memory.worker",
        )
        self.python = self.root / ".venv-memory/bin/python"

    def unavailable_reason(self):
        if not self.python.is_file():
            return "The Mind Palace environment is missing. Run make memory-setup once."
        if not (self.root / self.settings.memory.upstream_path / "src").is_dir():
            return "The pinned Mind Palace source is missing. Run make memory-setup once."
        return None

    def profile(self):
        cfg = self.settings.memory
        return {"model": cfg.model, "upstream_revision": cfg.upstream_revision}

    def environment(self):
        cfg = self.settings.memory
        return {
            "PUPPYPI_MEMORY_ENABLED": "1",
            "PUPPYPI_MEMORY_MODEL": cfg.model,
            "PUPPYPI_MIND_PALACE_PATH": cfg.upstream_path,
            "PUPPYPI_MEMORY_BUDGET_FILE": (
                str(Path(cfg.global_call_budget_file).expanduser().resolve())
                if cfg.global_call_budget_file else ""
            ),
            "PUPPYPI_MEMORY_GLOBAL_CALL_BUDGET": str(cfg.global_call_budget),
        }
