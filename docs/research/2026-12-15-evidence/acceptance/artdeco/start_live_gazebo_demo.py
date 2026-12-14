"""Live interactive Gazebo + Blackwell GPU 3DGS Operator Demo on http://127.0.0.1:18082."""

from __future__ import annotations

from dataclasses import replace
import json
import math
from pathlib import Path
import tempfile
import os

import uvicorn

from teach_and_find.mobile.api import create_app
from teach_and_find.sim.gazebo_device import GazeboRuntime, gazebo_console_settings

REPO_ROOT = Path(__file__).resolve().parents[2]
PROFILE_PATH = REPO_ROOT / "runs/compose-local/simulator/profile.json"
STATIC_DIR = REPO_ROOT / "teach_and_find/mobile/static"


def main() -> None:
    if not (STATIC_DIR / "index.html").is_file():
        raise FileNotFoundError(f"Built UI missing at {STATIC_DIR}; run npm --prefix web run build")
    profile = json.loads(PROFILE_PATH.read_text())

    cam_w = int(profile["camera_width"])
    cam_h = int(profile["camera_height"])
    fov = float(profile["camera_horizontal_fov_rad"])
    f_px = (cam_w * 0.5) / math.tan(fov * 0.5)

    with tempfile.TemporaryDirectory(prefix="puppypi-live-demo-") as data_dir:
        cfg = gazebo_console_settings(
            profile,
            Path(data_dir),
            relay_host="127.0.0.1",
            relay_port=int(profile["relay_port"]),
            app_port=18082,
            control_window_s=2.0,
            frame_max_age_s=2.0,
        )
        cfg = replace(
            cfg,
            mobile=replace(
                cfg.mobile,
                pairing_token=os.environ["PUPPYPI_OPERATOR_TOKEN"],
                static_dir=str(STATIC_DIR),
                allow_physical_motion=False,
            ),
            world_model=replace(
                cfg.world_model,
                enabled=True,
                worker_url="http://127.0.0.1:18575",
                calib_width=cam_w,
                calib_height=cam_h,
                calib_fx=f_px,
                calib_fy=f_px,
                calib_cx=cam_w * 0.5,
                calib_cy=cam_h * 0.5,
                stream_hz=4.0,
                request_timeout_s=30.0,
            ),
        )
        app = create_app(cfg, runtime=GazeboRuntime(cfg))
        print(
            f"LIVE_DEMO_READY url=http://127.0.0.1:18082 pairing_token=[omitted] "
            f"gazebo=127.0.0.1:{profile['relay_port']} gpu=127.0.0.1:18575 "
            f"intrinsics={cam_w}x{cam_h}@f={f_px:.2f}",
            flush=True,
        )
        uvicorn.run(app, host="127.0.0.1", port=18082, access_log=False)


if __name__ == "__main__":
    main()
