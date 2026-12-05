"""Host-owned lifecycle for explicitly prepared Scout simulator service pairs."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
from http.client import HTTPException as RemoteHTTPError
import logging
from math import isfinite
import os
from pathlib import Path
import re
import signal
import subprocess
from threading import Event, Lock
import time
from typing import BinaryIO, Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException

from deployment.simulation.compose_services import ComposeServiceStates, Simulator, prepare_targets
from deployment.simulation.operations import OperationJournal, OperationJournalWriteError
from teach_and_find.mobile.fleet.private import local_request, private_listener
from teach_and_find.mobile.fleet.registry import load_registry


log = logging.getLogger(__name__)


def blocked_action(services: ComposeServiceStates, action: str) -> str | None:
    blocked = services.blocked
    if not blocked:
        return None
    detail = ", ".join(f"{name} is {state}" for name, state in sorted(blocked.items()))
    remedy = ("Unpause the Docker services, then retry." if "paused" in blocked.values()
              else "Wait for the Docker service transition to finish, then retry.")
    return f"Cannot {action} simulator while {detail}. Maintenance remains active. {remedy}"


class SimulatorSupervisor:
    def __init__(self, targets, directory: Path, cpu_budget: float, memory_budget_mib: float):
        self.targets = targets
        self.directory = directory
        self.cpu_budget = cpu_budget
        self.memory_budget_mib = memory_budget_mib
        self.lock = Lock()
        self.journal = OperationJournal(directory)
        self.operations = self.journal.load()
        if self.operations.keys() - self.targets.keys():
            raise ValueError("Operation journal includes a simulator outside the prepared registry.")
        self.active: str | None = None
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="compose-operation")

    def scout(self, method: str, endpoint: str, *, timeout: float = 3.0):
        return local_request(self.directory / "scout.sock", method, endpoint, timeout=timeout)

    def operation_snapshot(self):
        with self.lock:
            self.reconcile()
            operations = self.operations
            busy = any(job["state"] == "running" for job in operations.values())
            return {"operations": operations, "busy": busy}

    def record(self, robot_id: str, job: dict) -> None:
        operations = {**self.operations, robot_id: job.copy()}
        self.journal.save(operations)
        self.operations = operations

    def hold_path(self, robot_id: str) -> Path:
        return self.directory / f"{robot_id}.hold"

    def reconcile(self) -> None:
        if self.active is not None or not any(job["state"] == "running" for job in self.operations.values()):
            return
        lease = self.journal.acquire()
        if lease is None:
            # The original Docker CLI still owns the inherited lock.
            return
        with lease:
            self.reconcile_interrupted()

    def reconcile_interrupted(self) -> None:
        for robot_id, job in self.operations.items():
            if job["state"] != "running":
                continue
            self.hold_path(robot_id).touch(mode=0o600)
            self.record(robot_id, {**job, "state": "failed",
                "error": "This operation was interrupted before its result could be saved. Maintenance remains active. "
                         "Start to verify the camera and confirm zero before releasing the hold."})

    def submit(self, robot_id: str, action: str):
        if robot_id not in self.targets:
            raise HTTPException(404, "Unknown simulator.")
        with self.lock:
            lease = self.journal.acquire() if self.active is None else None
            if lease is None:
                raise HTTPException(409, "A simulator operation is already running.")
            job = {"id": str(uuid4()), "action": action, "state": "running"}
            try:
                self.reconcile_interrupted()
                self.record(robot_id, job)
                self.active = robot_id
                self.executor.submit(self.run, self.targets[robot_id], job, lease)
            except BaseException:
                self.active = None
                lease.close()
                raise
            return job

    def run(self, target: Simulator, job: dict, lease: BinaryIO):
        outcome = {**job}
        release_hold = False
        try:
            if job["action"] == "start":
                release_hold = self.start(target, outcome, lease.fileno())
            else:
                self.stop(target, outcome, lease.fileno())
            outcome["state"] = "succeeded"
        except (OSError, RemoteHTTPError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            outcome.update(state="failed", error=str(error))
        finally:
            with self.lock:
                try:
                    self.record(target.id, outcome)
                    if release_hold:
                        try:
                            self.hold_path(target.id).unlink()
                        except OSError as error:
                            self.record(target.id, {**outcome, "state": "failed", "error": str(error)})
                except OperationJournalWriteError:
                    log.exception("Could not save %s operation %s for %s", job["action"], job["id"], target.id)
                finally:
                    # The Compose child releases its inherited lock when its own descriptor closes.
                    lease.close()
                    self.active = None

    def stopped_or_live(self, robot_id: str):
        status, robots = self.scout("GET", "/robots")
        if status != 200:
            raise RuntimeError("Scout inventory is unavailable.")
        return next((entry for entry in robots if entry["id"] == robot_id), None)

    def start(self, target: Simulator, outcome: dict, operation_fd: int) -> bool:
        services = {entry.id: entry.services() for entry in self.targets.values()}
        reserved = {robot_id for robot_id, inventory in services.items() if inventory.reserved}
        admitted = [self.targets[id] for id in reserved | {target.id}]
        cpus = sum(entry.cpus for entry in admitted)
        memory_mib = sum(entry.memory_mib for entry in admitted)
        outcome["reservation"] = {"cpus": cpus, "memory_mib": memory_mib}
        if cpus > self.cpu_budget or memory_mib > self.memory_budget_mib:
            raise RuntimeError(f"Fleet reservation {cpus:g} CPU / {memory_mib:g} MiB exceeds "
                               f"{self.cpu_budget:g} CPU / {self.memory_budget_mib:g} MiB.")
        target_services = services[target.id]
        if message := blocked_action(target_services, "start"):
            self.hold_path(target.id).touch(mode=0o600)
            raise RuntimeError(message)
        before = self.stopped_or_live(target.id)
        if before is None:
            raise RuntimeError("The simulator is missing from the live Scout registry.")
        active = target_services.running
        all_running = active == set(target.service_names)
        if all_running and before["bridge_ready"] and before["fresh"] and not before["maintenance"]:
            return False
        self.hold_path(target.id).touch(mode=0o600)
        if active == {"sdk"} or (all_running and before.get("bridge_fault")):
            # Verify Scout's control state again under the hold before replacing a service.
            before = self.stopped_or_live(target.id)
            if before is None:
                raise RuntimeError("The simulator is missing from the live Scout registry.")
        restart_faulted = (all_running and before["connected"] and before["fresh"]
                           and bool(before.get("bridge_fault")))
        simulation_services = tuple(name for name in target.service_names if name != "sdk")
        sdk_missing = "sdk" not in active and bool(active.intersection(simulation_services))
        world_missing = target.relay_service == "bridge" and "bridge" in active and "gazebo" not in active
        if restart_faulted:
            if before["armed"] or before.get("bridge_disarmed") is not True or before["bridge_ready"]:
                raise RuntimeError("Wait for the faulted simulator bridge to confirm disarmed control.")
            # An existing faulted SDK/bridge generation cannot be cleared by Compose up.
            target.compose("stop", *target.service_names, timeout=25, operation_fd=operation_fd)
            outcome["restarted_after_controller_fault"] = True
        elif sdk_missing:
            # Stop any surviving relay and simulated actuator before adopting a new SDK.
            target.compose("stop", *simulation_services, timeout=15 if len(simulation_services) == 1 else 25,
                           operation_fd=operation_fd)
            outcome["restarted_after_sdk_loss"] = True
        elif world_missing:
            # Rejoin the replacement world's network namespace on Start.
            target.compose("stop", "bridge", timeout=15, operation_fd=operation_fd)
            outcome["restarted_after_world_loss"] = True
        elif (active == {"sdk"} and not before["connected"] and not before["armed"]
              and target.sdk_failed_before_gazebo_start()):
            # There is no running or previously started simulator actuator in this service pair.
            target.compose("stop", "sdk", timeout=15, operation_fd=operation_fd)
            outcome["restarted_after_sdk_startup_failure"] = True
        reuses_bridge = target.relay_service in active and not (restart_faulted or sdk_missing or world_missing)
        try:
            target.compose("up", "-d", "--wait", "--wait-timeout", "60", timeout=70, operation_fd=operation_fd)
        except (RuntimeError, subprocess.TimeoutExpired) as error:
            probe = target.readiness_failure()
            if probe is None:
                raise
            outcome["compose_error"] = str(error)
            outcome["startup_probe"] = probe
            raise RuntimeError(f"{probe['output']} Drive remains locked.") from error
        deadline = time.monotonic() + 8
        prior_source = (before["frame_id"] or "").split(":")[0]
        while time.monotonic() < deadline:
            actual = self.stopped_or_live(target.id)
            source = (actual["frame_id"] or "").split(":")[0] if actual else ""
            if actual and actual["bridge_ready"] and actual["fresh"] and not actual["armed"] and source and (
                reuses_bridge or source != prior_source
            ):
                self.confirm_zero(target, outcome, "startup_stop")
                outcome["frame_id"] = actual["frame_id"]
                return True
            time.sleep(0.2)
        raise RuntimeError("Compose started but Scout did not receive ready camera/control state.")

    def stop(self, target: Simulator, outcome: dict, operation_fd: int):
        self.hold_path(target.id).touch(mode=0o600)
        services = target.services()
        if message := blocked_action(services, "stop"):
            raise RuntimeError(message)
        if services.reserved:
            self.confirm_zero(target, outcome, "stop")
            target.compose("stop", *target.service_names, timeout=25, operation_fd=operation_fd)
            if target.services().reserved:
                raise RuntimeError("Compose still reports an active target service after Stop.")

    def confirm_zero(self, target: Simulator, outcome: dict, key: str):
        status, receipt = self.scout("POST", f"/robots/{target.id}/quiesce", timeout=4)
        outcome[key] = receipt
        if status != 200 or not receipt.get("acknowledged_at"):
            if receipt.get("bridge_acknowledged_at"):
                raise RuntimeError("Bridge accepted Halt, but the original SDK did not confirm zero. Maintenance is still held.")
            raise RuntimeError("Relay did not acknowledge zero. Maintenance is still held.")
        # Persist the confirmed stage before proceeding with the lifecycle action.
        with self.lock:
            self.record(target.id, outcome)


def create_server(supervisor: SimulatorSupervisor):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/operations")
    def operations():
        try:
            return supervisor.operation_snapshot()
        except (OSError, RuntimeError, ValueError) as error:
            raise HTTPException(503, str(error)) from error

    @app.post("/robots/{robot_id}/{action}", status_code=202)
    def action(robot_id: str, action: Literal["start", "stop"]):
        try:
            return supervisor.submit(robot_id, action)
        except OperationJournalWriteError as error:
            raise HTTPException(503, str(error)) from error

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--registry", required=True, type=Path)
    parser.add_argument("--profiles", required=True, type=Path)
    parser.add_argument("--management-dir", required=True, type=Path)
    parser.add_argument("--cpu-budget", required=True, type=float)
    parser.add_argument("--memory-budget-mib", required=True, type=float)
    args = parser.parse_args()
    if (not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", args.project)
            or not (isfinite(args.cpu_budget) and args.cpu_budget > 0)
            or not (isfinite(args.memory_budget_mib) and args.memory_budget_mib > 0)
            or not os.environ.get("SCOUT_SIMULATION_NETWORK")):
        parser.error("Invalid Compose project, resource budget or private network.")
    with (args.management_dir / "supervisor.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        targets = prepare_targets(load_registry(args.registry), args.project, args.profiles)
        service = SimulatorSupervisor(targets, args.management_dir, args.cpu_budget, args.memory_budget_mib)
        stopped = Event()
        for name in (signal.SIGINT, signal.SIGTERM):
            signal.signal(name, lambda *_: stopped.set())
        with service.executor, private_listener(create_server(service), args.management_dir / "supervisor.sock"):
            stopped.wait()


if __name__ == "__main__":
    main()
