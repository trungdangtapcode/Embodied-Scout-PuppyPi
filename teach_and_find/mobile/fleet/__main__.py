"""Run the Compose operator against configured Gazebo and physical targets."""

import argparse
from contextlib import ExitStack
from pathlib import Path
import os
import signal

import uvicorn

from teach_and_find.config import Settings
from teach_and_find.mobile.fleet.api import create_fleet_app
from teach_and_find.mobile.fleet.maintenance import maintenance_app
from teach_and_find.mobile.fleet.private import private_listener
from teach_and_find.mobile.fleet.registry import load_registry
from teach_and_find.mobile.fleet.runtimes import build_robots


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--profiles", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--credentials-dir", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--stop-deadline", type=float, default=1.0)
    parser.add_argument("--management-dir", type=Path)
    parser.add_argument("--relay-dir", type=Path, default=os.getenv("PUPPYPI_FLEET_RELAY_DIR"))
    args = parser.parse_args()
    if not 0 < args.stop_deadline <= 3 or not 1 <= args.port <= 65535:
        parser.error("Stop deadline or listen port is outside the supported range.")
    registry = load_registry(args.registry)

    with ExitStack() as leases:
        robots = build_robots(
            registry, profiles=args.profiles, data_dir=args.data_dir, relay_dir=args.relay_dir,
            port=args.port, management_dir=args.management_dir, leases=leases,
        )
        app = create_fleet_app(Settings(), robots, stop_deadline_s=args.stop_deadline,
                               management_dir=args.management_dir)
        with open(args.credentials_dir / "pairing-code.txt", "w",
                  opener=lambda name, flags: os.open(name, flags, 0o600)) as code:
            code.write(app.state.sessions.token)
        server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=args.port, access_log=False))
        # Uvicorn replays the shutdown signal after draining HTTP. Let it
        # return here so the private listener unlinks its host-mounted socket.
        for name in (signal.SIGINT, signal.SIGTERM):
            leases.callback(signal.signal, name, signal.signal(name, server.handle_exit))
        if args.management_dir:
            maintenance = maintenance_app(robots, app.state.robot_apps, args.management_dir, args.stop_deadline)
            leases.enter_context(private_listener(maintenance, args.management_dir / "scout.sock"))
        server.run()


if __name__ == "__main__":
    main()
