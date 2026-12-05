"""Explicit disposable simulator host, with truth logged for evaluation only."""

import argparse
from contextlib import nullcontext
from dataclasses import replace
import json
from pathlib import Path
import signal

import uvicorn

from teach_and_find.config import Settings
from teach_and_find.mobile.api import create_app
from teach_and_find.mobile.runtime import OperatorRuntime


def stop_requested(signum, _frame):
    raise SystemExit(128 + signum)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--port", type=int, default=18784)
    parser.add_argument("--admin-port", type=int)
    parser.add_argument("--admin-static-dir")
    parser.add_argument("--credentials-dir")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, stop_requested)
    cfg = Settings()
    cfg = replace(cfg, mobile=replace(cfg.mobile, robot_mode="search-sim"))
    if args.admin_port is not None:
        from teach_and_find.mobile.search_console import DEFAULT_STATIC, configured_search, search_console

        cfg = configured_search(cfg, args.port)
    runtime = OperatorRuntime(cfg)
    runtime.device.evaluation_enabled = True
    try:
        console = (search_console(cfg, args.admin_port, runtime=runtime,
                                  static_dir=args.admin_static_dir or DEFAULT_STATIC,
                                  credentials_dir=args.credentials_dir)
                   if args.admin_port is not None else nullcontext(create_app(cfg, runtime=runtime)))
        with console as app:
            uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)
    finally:
        Path(args.output).write_text(
            json.dumps(
                {
                    "source": "renderer_truth_evaluation_only_never_controller_input",
                    "trajectory": list(runtime.device.evaluation_trajectory),
                    "frames": list(runtime.device.evaluation_frames),
                    "collisions": runtime.device.evaluation_collisions,
                    "collision_measurement": getattr(
                        runtime.device, "evaluation_collision_method", None
                    ),
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
