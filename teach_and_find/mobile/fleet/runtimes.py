"""Compose each configured target with its existing camera and control runtime."""

from contextlib import ExitStack
from dataclasses import replace
import fcntl
import json
import os
from pathlib import Path

from teach_and_find.config import (
    Settings,
    WONDERPI_FORWARD_CM_S,
    WONDERPI_NORMAL,
    WONDERPI_YAW_RAD_S,
)
from teach_and_find.mobile.fleet.api import FleetRobot
from teach_and_find.mobile.fleet.registry import (
    FleetTarget,
    GazeboRobotConfig,
    PhysicalRobotConfig,
)
from teach_and_find.mobile.runtime import OperatorRuntime
from teach_and_find.sim.gazebo_device import GazeboRuntime, gazebo_console_settings


def physical_settings(
    entry: PhysicalRobotConfig, store: Path, relay_dir: Path
) -> Settings:
    cfg = Settings()
    camera = relay_dir / f"{entry.id}.camera.sock"
    command = relay_dir / f"{entry.id}.command.sock"
    if any(len(os.fsencode(path)) >= 108 for path in (camera, command)):
        raise ValueError(f"Physical relay socket path is too long for {entry.id}.")
    drive = entry.drive != "disabled"
    return replace(
        cfg,
        assistant=replace(cfg.assistant, data_dir=str(store)),
        mobile=replace(
            cfg.mobile,
            robot_mode="relay",
            allow_physical_motion=drive,
            manual_speed_cm_s=WONDERPI_FORWARD_CM_S,
            manual_yaw_rate_rad_s=WONDERPI_YAW_RAD_S,
            manual_pitch_rad=0,
            continuous_drive=entry.drive == "wonderpi_normal_continuous",
        ),
        motion=replace(cfg.motion, max_vx_cm_s=WONDERPI_FORWARD_CM_S),
        edge_relay=replace(
            cfg.edge_relay,
            unix_socket=str(camera),
            command_unix_socket=str(command),
            expected_robot_id=entry.id,
            control_profile=WONDERPI_NORMAL if drive else None,
        ),
        enrollment=replace(cfg.enrollment, enabled=False),
        tracking=replace(cfg.tracking, enabled=False),
        memory=replace(cfg.memory, enabled=False),
        vision=replace(cfg.vision, enabled=False),
        search=replace(cfg.search, enabled=False),
        waypoints=replace(cfg.waypoints, enabled=False),
    )


def build_robots(
    registry: list[FleetTarget],
    *,
    profiles: Path,
    data_dir: Path,
    relay_dir: Path | None,
    port: int,
    management_dir: Path | None,
    leases: ExitStack,
) -> list[FleetRobot]:
    if any(isinstance(entry, PhysicalRobotConfig) for entry in registry):
        if relay_dir is None or not relay_dir.is_dir():
            raise ValueError(
                "Physical Fleet targets require the mounted private relay directory."
            )
    robots = []
    for entry in registry:
        store = data_dir / entry.id
        store.mkdir(exist_ok=True)
        if store.is_symlink():
            raise ValueError("Fleet evidence directories cannot alias another target.")
        if isinstance(entry, GazeboRobotConfig):
            profile = json.loads((profiles / entry.id / "profile.json").read_bytes())
            if profile.get("backend") != "hiwonder_sdk_qemu_v1":
                raise ValueError(
                    "Fleet simulation requires the original Hiwonder SDK profile."
                )
            lock = leases.enter_context((store / "gazebo-session.lock").open("a"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            cfg = gazebo_console_settings(
                profile,
                store,
                entry.relay_host,
                profile["relay_port"],
                port,
                None,
                None,
            )
            runtime = GazeboRuntime(cfg)
            if management_dir:
                runtime.maintenance_hold = management_dir / f"{entry.id}.hold"
        else:
            assert relay_dir is not None
            lock = leases.enter_context((store / "pi-session.lock").open("a"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            runtime = OperatorRuntime(physical_settings(entry, store, relay_dir))
        robots.append(FleetRobot(entry.id, entry.name, runtime))
    return robots
