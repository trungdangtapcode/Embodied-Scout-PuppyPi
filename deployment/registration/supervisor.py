"""Own optional inference workers for Scout Fleet."""

import argparse
from contextlib import ExitStack
from dataclasses import replace
import fcntl
from pathlib import Path
import signal
from threading import Event, Lock
from typing import Literal

from fastapi import FastAPI, HTTPException

from teach_and_find.config import Settings
from teach_and_find.errors import AssistantError
from teach_and_find.mobile.admin.enrollment import ManagedEnrollment
from teach_and_find.mobile.admin.memory import ManagedMemory
from teach_and_find.mobile.admin.tracking import ManagedTracking
from teach_and_find.mobile.fleet.private import private_listener
from teach_and_find.mobile.fleet.registry import GazeboRobotConfig, load_registry


def create_server(workers):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    admission = Lock()

    def worker(robot_id, kind):
        target = workers.get((robot_id, kind))
        if target is None:
            raise HTTPException(404, "This worker is unavailable for the selected robot.")
        return target

    @app.get("/robots/{robot_id}")
    def info(robot_id: str):
        return worker(robot_id, "enrollment").info()

    @app.get("/robots/{robot_id}/{kind}")
    def optional_info(robot_id: str, kind: Literal["tracking", "memory"]):
        return worker(robot_id, kind).info()

    @app.post("/robots/{robot_id}/{action}")
    def action(robot_id: str, action: Literal["start", "stop"]):
        return change(robot_id, "enrollment", action)

    @app.post("/robots/{robot_id}/{kind}/{action}")
    def optional_action(robot_id: str, kind: Literal["tracking", "memory"], action: Literal["start", "stop"]):
        return change(robot_id, kind, action)

    def change(robot_id, kind, action):
        target = worker(robot_id, kind)
        if not admission.acquire(blocking=False):
            raise HTTPException(409, "A model worker operation is already running.")
        try:
            if action == "stop":
                target.stop()
            else:
                for (other_id, other_kind), other in workers.items():
                    if (
                        kind != "memory" and other_kind != "memory"
                        and other is not target and other.info()["pid"]
                    ):
                        if kind == other_kind == "enrollment":
                            raise HTTPException(409, f"{other_id} owns the fleet's CPU registration slot.")
                        raise HTTPException(409, f"{other_id} owns the fleet's CPU model slot ({other.label}).")
                target.start()
            return target.info()
        except AssistantError as error:
            raise HTTPException(409, str(error)) from error
        except OSError as error:
            raise HTTPException(503, f"Model worker operation failed ({type(error).__name__}).") from error
        finally:
            admission.release()

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", required=True, type=Path)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--management-dir", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    registry = load_registry(args.registry)
    settings = Settings()
    stopped = Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        signal.signal(name, lambda *_: stopped.set())
    with ExitStack() as ownership:
        lock = ownership.enter_context((args.management_dir / "registration.lock").open("a"))
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        workers = {}
        for entry in registry:
            if not isinstance(entry, GazeboRobotConfig):
                continue
            store = args.data_dir / entry.id
            if store.is_symlink() or not store.is_dir():
                parser.error(f"Scout must prepare the evidence directory for {entry.id} first.")
            worker_logs = args.management_dir / entry.id
            worker_logs.mkdir(exist_ok=True, mode=0o700)
            cfg = replace(settings, assistant=replace(settings.assistant, data_dir=str(store.resolve())))
            managed = ManagedEnrollment(cfg, root, worker_logs)
            workers[entry.id, "enrollment"] = managed
            ownership.callback(managed.stop)
            if settings.tracking.enabled:
                managed_tracking = ManagedTracking(cfg, root, worker_logs)
                workers[entry.id, "tracking"] = managed_tracking
                ownership.callback(managed_tracking.stop)
            if settings.memory.enabled:
                managed_memory = ManagedMemory(cfg, root, worker_logs)
                workers[entry.id, "memory"] = managed_memory
                ownership.callback(managed_memory.stop)
        ownership.enter_context(private_listener(create_server(workers), args.management_dir / "registration.sock"))
        stopped.wait()


if __name__ == "__main__":
    main()
