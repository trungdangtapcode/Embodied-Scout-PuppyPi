#!/usr/bin/env python3
"""Build/start/stop an owned Gazebo session; never prune unrelated Docker data."""

import argparse
from dataclasses import replace
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import signal
import sys


# Keep direct execution supported from Python, Make and the Scout image.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from deployment.simulation.operator_host import lock_session_store, serve
from teach_and_find.config import VENDOR_SDK_CALLBACKS, Settings, VendorSdkSettings


def decimal_cpus(value):
    try:
        cpus = Decimal(value)
    except InvalidOperation as error:
        raise argparse.ArgumentTypeError("Expected a decimal CPU allocation") from error
    if not cpus.is_finite() or cpus <= 0:
        raise argparse.ArgumentTypeError("Expected a positive finite CPU allocation")
    return cpus


def main():
    def interrupt(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGHUP, interrupt)
    cfg = Settings().gazebo
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["setup", "run", "prepare-compose", "serve-compose"])
    parser.add_argument("--compose-dir", type=Path, help="Private runtime directory of a Compose simulator pair")
    parser.add_argument("--relay-host", help="Compose DNS name of the selected Gazebo relay")
    parser.add_argument("--credentials-dir", type=Path, help="Private runtime storage for console access codes")
    parser.add_argument("--observation-experiments", action="store_true", help="Allow explicitly enabled stationary tracking/recorded memory; quality unqualified")
    parser.add_argument("--registration", action="store_true", help="Start original SAM 2.1 image registration in an isolated worker")
    parser.add_argument("--data-dir", type=Path, help="Explicit persistent evidence store; registration defaults to data/gazebo-registration")
    parser.add_argument("--relay-port", type=int, default=cfg.relay_port)
    parser.add_argument("--app-port", type=int, default=cfg.app_port)
    parser.add_argument("--admin-port", type=int, help="Start the separate loopback host dashboard")
    parser.add_argument("--admin-static-dir", type=Path, help="Use a prebuilt host administration bundle")
    parser.add_argument("--control-window-s", type=float, default=Settings().mobile.control_challenge_s)
    parser.add_argument("--command-lease-s", type=float, default=Settings().mobile.command_lease_s,
                        help="Operator heartbeat lease. The local Gazebo controller is independent.")
    parser.add_argument("--frame-max-age-s", type=float, default=Settings().mobile.max_frame_age_s)
    parser.add_argument("--camera-hz", type=float, default=cfg.camera_hz,
                        help="Gazebo sensor rate for this run, in Hz")
    parser.add_argument("--camera-drop-every", type=int, default=cfg.camera_drop_every,
                        help="Omit every Nth RGB callback in the simulation. Zero disables omission.")
    parser.add_argument("--backend", choices=["custom_kdl_trot_v1", "hiwonder_sdk_qemu_v1"], default=cfg.backend)
    parser.add_argument("--sdk-profile", choices=sorted(VENDOR_SDK_CALLBACKS), default=cfg.vendor_sdk_profile,
                        help="Explicit original SDK gait profile; no automatic selection on failure")
    parser.add_argument("--physical-model", choices=["puppypi_published_specs_v1", "vendor_cad_v1"],
                        default=cfg.physical_model,
                        help="Explicit robot physical parameters; vendor_cad_v1 keeps vendor CAD-default inertials")
    parser.add_argument("--scene", default=cfg.scene,
                        choices=["furnished_room_v1", "diagnostic_room_v1"],
                        help="Explicit authored Gazebo world; never a fallback")
    parser.add_argument("--serve", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--launcher-read-fd", type=int, help=argparse.SUPPRESS)
    parser.add_argument("--jpeg-quality", type=int, default=cfg.stream_jpeg_quality,
                        metavar="1..100", help="Explicit JPEG compression profile; source resolution is unchanged")
    parser.add_argument("--render-threads", type=int, default=cfg.software_render_threads,
                        metavar="1..16", help="Explicit Mesa software rendering thread limit")
    parser.add_argument("--bridge-cpus", type=decimal_cpus, metavar="CPUS",
                        help="Experimental separate ROS bridge CPU allocation within the Compose simulator quota")
    parser.add_argument("--bridge-opencv-threads", type=int, metavar="THREADS",
                        help="Limit OpenCV threads in the experimental separate Compose bridge")
    parser.add_argument("--cpu-period-us", type=int, default=cfg.cpu_period_us,
                        help="Optional Gazebo CFS period in microseconds at the configured CPU limit")
    parser.add_argument("--tunnel", action="store_true", help="Start an owned temporary Cloudflare HTTPS tunnel")
    args = parser.parse_args()
    if args.admin_port is not None and (not 1 <= args.admin_port <= 65535 or args.admin_port in {args.app_port, args.relay_port}):
        parser.error("Admin requires a distinct port in the range 1..65535")
    if not 1 <= args.jpeg_quality <= 100:
        parser.error("--jpeg-quality must be between 1 and 100")
    if not 1 <= args.render_threads <= 16:
        parser.error("--render-threads must be between 1 and 16")
    if args.bridge_cpus is not None and args.action != "prepare-compose":
        parser.error("--bridge-cpus requires prepare-compose")
    if args.bridge_opencv_threads is not None and (args.bridge_cpus is None or args.bridge_opencv_threads < 1):
        parser.error("--bridge-opencv-threads requires --bridge-cpus and a positive thread limit")
    if not all(0 < t <= 10 for t in (args.control_window_s, args.command_lease_s, args.frame_max_age_s)):
        parser.error("Control, lease and image windows must be within (0, 10] seconds")
    if not 0 < args.camera_hz <= cfg.camera_hz:
        parser.error(f"--camera-hz must be positive and at most {cfg.camera_hz} Hz")
    if args.camera_drop_every < 0 or args.camera_drop_every == 1:
        parser.error("--camera-drop-every must be zero or at least two")
    if args.serve:
        profile = json.loads((args.serve / "profile.json").read_text())
        serve(profile, args.serve, args.relay_port, args.app_port, args.data_dir,
              args.control_window_s, args.frame_max_age_s, admin_port=args.admin_port,
              admin_static_dir=args.admin_static_dir, command_lease_s=args.command_lease_s)
        return
    if args.action == "serve-compose":
        if not all((args.compose_dir, args.relay_host, args.data_dir, args.credentials_dir)) or args.tunnel:
            parser.error("serve-compose requires a Compose directory, relay host, data directory and credentials directory")
        profile = json.loads((args.compose_dir / "profile.json").read_text())
        args.credentials_dir.mkdir(mode=0o700, exist_ok=True)
        with lock_session_store(args.data_dir):
            serve(profile, args.compose_dir, profile["relay_port"], args.app_port, args.data_dir,
                  args.control_window_s, args.frame_max_age_s, admin_port=args.admin_port,
                  admin_static_dir=args.admin_static_dir, relay_host=args.relay_host, bind_host="0.0.0.0",
                  credentials_dir=args.credentials_dir, embedded_worker_management=False,
                  command_lease_s=args.command_lease_s)
        return
    from deployment.simulation.runtime_container import gazebo_cpu_resources, prepare_compose, setup

    try:
        gazebo_cpu_resources(cfg.cpu_limit, args.cpu_period_us)
    except ValueError as error:
        parser.error(str(error))
    slow_camera = args.camera_hz != cfg.camera_hz or args.camera_drop_every
    cfg = replace(cfg, backend=args.backend, vendor_sdk_profile=args.sdk_profile, camera_hz=args.camera_hz,
                  camera_drop_every=args.camera_drop_every,
                  camera_max_age_s=args.frame_max_age_s if slow_camera else cfg.camera_max_age_s,
                  vendor_sdk_callback=VENDOR_SDK_CALLBACKS[args.sdk_profile],
                  physical_model=args.physical_model,
                  scene=args.scene, observation_experiments=args.observation_experiments,
                  registration_enabled=args.registration,
                  software_render_threads=args.render_threads,
                  cpu_period_us=args.cpu_period_us,
                  stream_jpeg_quality=args.jpeg_quality)
    if cfg.backend == "hiwonder_sdk_qemu_v1" and cfg.vendor_sdk_profile == "joystick-autogait":
        sdk = VendorSdkSettings()
        # Original joystick envelope; the bridge and SDK guest enforce the same bound.
        cfg = replace(cfg, manual_speed_cm_s=sdk.joystick_forward_max_cm_s, manual_yaw_rad_s=sdk.joystick_yaw_rad_s,
                      maximum_forward_m_s=sdk.joystick_forward_max_cm_s / 100)
    if args.action == "setup":
        setup(cfg)
        return
    if args.action == "prepare-compose":
        if args.compose_dir is None or cfg.backend != "hiwonder_sdk_qemu_v1":
            parser.error("prepare-compose requires --compose-dir and --backend hiwonder_sdk_qemu_v1")
        if args.relay_port != cfg.relay_port or args.tunnel:
            parser.error("Compose uses the private relay port and does not start a tunnel")
        try:
            prepare_compose(cfg, args.compose_dir, bridge_cpus=args.bridge_cpus,
                            bridge_opencv_threads=args.bridge_opencv_threads)
        except ValueError as error:
            parser.error(str(error))
        return
    from deployment.simulation.native_session import launch_supervisor, supervise_session

    if args.launcher_read_fd is None:
        return launch_supervisor()
    supervise_session(cfg, args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
