"""Run the local mobile console with a synthetic robot unless explicitly configured."""

import argparse
from dataclasses import replace

from teach_and_find.config import Settings, WONDERPI_FORWARD_CM_S, WONDERPI_NORMAL, WONDERPI_YAW_RAD_S
from teach_and_find.mobile.api import create_app


def main():
    import uvicorn

    cfg = Settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=cfg.mobile.host)
    parser.add_argument("--port", type=int, default=cfg.mobile.port)
    parser.add_argument("--robot", choices=["mock", "search-sim", "relay"], default="mock")
    parser.add_argument("--relay-host")
    parser.add_argument("--relay-port", type=int, default=cfg.edge_relay.port)
    parser.add_argument("--relay-robot-id", help="Require the selected physical relay identity")
    parser.add_argument("--relay-command-port", type=int)
    parser.add_argument("--allow-motion", action="store_true")
    parser.add_argument("--wonderpi-normal", action="store_true",
                        help="Require the Hiwonder Normal drive profile on the physical relay")
    parser.add_argument("--continuous-drive", action="store_true",
                        help="Require the relay's continuous WonderPi Normal Drive policy")
    parser.add_argument("--prepare-relay", action="store_true",
                        help="Explicit zero-only physical relay preflight before serving")
    parser.add_argument("--manual-speed-cm-s", type=float, default=cfg.mobile.manual_speed_cm_s)
    parser.add_argument("--manual-yaw-rad-s", type=float, default=cfg.mobile.manual_yaw_rate_rad_s)
    parser.add_argument("--control-window-s", type=float, default=cfg.mobile.control_challenge_s,
                        help="Explicit control challenge acceptance window; does not change motion lease")
    parser.add_argument("--command-lease-s", type=float, default=cfg.mobile.command_lease_s,
                        help="Explicit active motion lease duration in seconds")
    parser.add_argument("--frame-max-age-s", type=float, default=cfg.mobile.max_frame_age_s)
    parser.add_argument("--manual-pitch-deg", type=float,
                        help="Explicit body pitch for manual control; physical Stand uses zero")
    parser.add_argument("--data-dir", default=cfg.assistant.data_dir)
    parser.add_argument("--ssl-certfile")
    parser.add_argument("--ssl-keyfile")
    parser.add_argument("--admin-port", type=int, help="Enable loopback Admin for calibrated search-sim")
    parser.add_argument("--admin-static-dir")
    parser.add_argument("--credentials-dir", help="Write the pairing and Admin codes to private files")
    args = parser.parse_args()
    if args.robot == "relay" and not args.relay_host:
        parser.error("--robot relay requires an explicitly selected --relay-host")
    if args.relay_robot_id is not None and (args.robot != "relay" or not args.relay_robot_id.strip()):
        parser.error("--relay-robot-id requires --robot relay and a nonempty identity")
    if args.prepare_relay and (args.robot != "relay" or not args.allow_motion):
        parser.error("--prepare-relay requires --robot relay and --allow-motion")
    if args.continuous_drive and not args.wonderpi_normal:
        parser.error("--continuous-drive requires --wonderpi-normal")
    if args.wonderpi_normal:
        if args.robot != "relay":
            parser.error("--wonderpi-normal requires --robot relay")
        if args.allow_motion and not args.prepare_relay:
            parser.error("Motion-enabled WonderPi Normal requires --prepare-relay")
        args.manual_speed_cm_s = WONDERPI_FORWARD_CM_S
        args.manual_yaw_rad_s = WONDERPI_YAW_RAD_S
        cfg = replace(cfg, motion=replace(cfg.motion, max_vx_cm_s=WONDERPI_FORWARD_CM_S))
    if args.relay_command_port is not None and not 1 <= args.relay_command_port <= 65535:
        parser.error("Invalid command relay port")
    if not 0 < args.manual_speed_cm_s <= cfg.motion.max_vx_cm_s:
        parser.error("Manual speed must be positive and within configured motion limits")
    if not 0 <= args.manual_yaw_rad_s <= cfg.motion.max_yaw_rate_rad_s:
        parser.error("Manual yaw rate must be within configured motion limits")
    if not 0 < args.control_window_s <= 10 or not 0 < args.command_lease_s <= 10 or not 0 < args.frame_max_age_s <= 10:
        parser.error("Control, lease, and displayed-frame acceptance windows must be within (0, 10] seconds")
    import math
    if args.manual_pitch_deg is not None and not (
        math.isfinite(args.manual_pitch_deg)
        and cfg.motion.min_pitch_rad <= math.radians(args.manual_pitch_deg) <= cfg.motion.max_pitch_rad
    ):
        parser.error("Manual pitch must be within configured posture limits")
    cfg = replace(
        cfg,
        mobile=replace(
            cfg.mobile, robot_mode=args.robot, allow_physical_motion=args.allow_motion,
            manual_speed_cm_s=args.manual_speed_cm_s,
            manual_yaw_rate_rad_s=args.manual_yaw_rad_s,
            control_challenge_s=args.control_window_s,
            command_lease_s=args.command_lease_s,
            continuous_drive=args.continuous_drive,
            max_frame_age_s=args.frame_max_age_s,
            manual_pitch_rad=(cfg.mobile.manual_pitch_rad if args.manual_pitch_deg is None
                              else math.radians(args.manual_pitch_deg)),
        ),
        assistant=replace(cfg.assistant, data_dir=args.data_dir),
        edge_relay=replace(
            cfg.edge_relay,
            host=args.relay_host or cfg.edge_relay.host,
            port=args.relay_port,
            expected_robot_id=args.relay_robot_id,
            command_port=args.relay_command_port,
            control_profile=WONDERPI_NORMAL if args.wonderpi_normal else None,
        ),
    )
    if args.admin_port is not None:
        if args.ssl_certfile or args.ssl_keyfile or args.host not in {"127.0.0.1", "0.0.0.0"}:
            parser.error("Managed search-sim uses the operator's IPv4 loopback HTTP endpoint.")
        if not 1 <= args.admin_port <= 65535 or args.admin_port == args.port:
            parser.error("Use a distinct Admin port between 1 and 65535.")
        from teach_and_find.mobile.search_console import DEFAULT_STATIC, configured_search, search_console

        try:
            cfg = configured_search(cfg, args.port)
        except ValueError as error:
            parser.error(str(error))
        with search_console(cfg, args.admin_port, static_dir=args.admin_static_dir or DEFAULT_STATIC,
                            credentials_dir=args.credentials_dir) as app:
            uvicorn.run(app, host=args.host, port=args.port, access_log=False)
        return
    if args.prepare_relay:
        from teach_and_find.mobile.devices import RelayRobot
        from teach_and_find.mobile.runtime import OperatorRuntime
        device = RelayRobot(cfg)
        try:
            device.prepare_control()
            app = create_app(cfg, runtime=OperatorRuntime(cfg, device))
        except BaseException:
            device.close()
            raise
        print("Physical relay zero preflight acknowledged; controls remain disarmed.", flush=True)
    else:
        app = create_app(cfg)
    print(
        f"PuppyPi console: {'selected physical relay' if args.robot == 'relay' else args.robot + ' synthetic preview'}",
        flush=True,
    )
    print(
        f"Pairing code (enter on your device): {app.state.sessions.token}", flush=True
    )
    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        ssl_certfile=args.ssl_certfile,
        ssl_keyfile=args.ssl_keyfile,
        access_log=False,
    )


if __name__ == "__main__":
    main()
