"""Run the local mobile console with a synthetic robot unless explicitly configured."""

import argparse
from dataclasses import replace

from teach_and_find.config import Settings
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
    parser.add_argument("--relay-command-port", type=int)
    parser.add_argument("--allow-motion", action="store_true")
    parser.add_argument("--prepare-relay", action="store_true",
                        help="Explicit zero-only physical relay preflight before serving")
    parser.add_argument("--manual-speed-cm-s", type=float, default=cfg.mobile.manual_speed_cm_s)
    parser.add_argument("--manual-yaw-rad-s", type=float, default=cfg.mobile.manual_yaw_rate_rad_s)
    parser.add_argument("--control-window-s", type=float, default=cfg.mobile.control_challenge_s,
                        help="Explicit control challenge acceptance window; does not change motion lease")
    parser.add_argument("--frame-max-age-s", type=float, default=cfg.mobile.max_frame_age_s)
    parser.add_argument("--manual-pitch-deg", type=float,
                        help="Explicit body pitch for manual control; physical Stand uses zero")
    parser.add_argument("--data-dir", default=cfg.assistant.data_dir)
    parser.add_argument("--ssl-certfile")
    parser.add_argument("--ssl-keyfile")
    args = parser.parse_args()
    if args.robot == "relay" and not args.relay_host:
        parser.error("--robot relay requires an explicitly selected --relay-host")
    if args.prepare_relay and (args.robot != "relay" or not args.allow_motion):
        parser.error("--prepare-relay requires --robot relay and --allow-motion")
    if args.relay_command_port is not None and not 1 <= args.relay_command_port <= 65535:
        parser.error("Invalid command relay port")
    if not 0 < args.manual_speed_cm_s <= cfg.motion.max_vx_cm_s:
        parser.error("Manual speed must be positive and within configured motion limits")
    if not 0 <= args.manual_yaw_rad_s <= cfg.motion.max_yaw_rate_rad_s:
        parser.error("Manual yaw rate must be within configured motion limits")
    if not 0 < args.control_window_s <= 3 or not 0 < args.frame_max_age_s <= 3:
        parser.error("Control and displayed-frame acceptance windows must be within (0, 3] seconds")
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
            max_frame_age_s=args.frame_max_age_s,
            manual_pitch_rad=(cfg.mobile.manual_pitch_rad if args.manual_pitch_deg is None
                              else math.radians(args.manual_pitch_deg)),
        ),
        assistant=replace(cfg.assistant, data_dir=args.data_dir),
        edge_relay=replace(
            cfg.edge_relay,
            host=args.relay_host or cfg.edge_relay.host,
            port=args.relay_port,
            command_port=args.relay_command_port,
        ),
    )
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
