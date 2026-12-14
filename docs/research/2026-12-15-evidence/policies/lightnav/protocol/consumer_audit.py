"""Use original LightNav consumers to audit sign and frame semantics."""
from importlib.metadata import version
import json
import math
from pathlib import Path

import numpy as np
import yaml

from lightnav.traj_vocab import diff_from_abs
from lightnav.velocity import first_waypoint_to_velocity_cmd
from vln_mujoco.mpc import (
    A_MAX_V, A_MAX_W, HORIZON, MPC_DT_S, OBJNAV_V_MAX, Q_WEIGHTS, R_WEIGHTS, W_MAX,
    MPCController, build_pose_aligned_reference, project_body_to_world, project_world_to_local,
)
from vln_mujoco.vln_client import VlnClient

ROOT = Path("runs/lightnav05-wire-audit")
UPSTREAM = Path(".upstream/follow-lightnav05")
ARCHIVE = Path("docs/research/2026-12-08-lightnav05-reverse-audit/evidence.json")

def probe_consumers(waypoints, dt_s, habitat):
    pose = np.array([1.5, 2.0, math.pi / 2])
    world = project_body_to_world(waypoints, pose)
    reference = build_pose_aligned_reference(world, pose, horizon=HORIZON, weights=Q_WEIGHTS)
    local = project_world_to_local(reference, pose)
    mpc = MPCController(horizon=HORIZON, dt_s=MPC_DT_S, w_max=W_MAX,
                        a_max_v=A_MAX_V, a_max_w=A_MAX_W, q_weights=Q_WEIGHTS, r_weights=R_WEIGHTS)
    lin_mps, yaw_rad_s = mpc.solve(np.zeros(3), local, (0.0, 0.0), OBJNAV_V_MAX)
    velocity_command = first_waypoint_to_velocity_cmd(waypoints[0], dt_s, habitat["lin_vel_range"],
                                                      habitat["ang_vel_range"])
    raw_lin = velocity_command["action_args"]["linear_velocity"]
    lower, upper = habitat["lin_vel_range"]
    return {
        "world_first_delta_m": (world[0, :2] - pose[:2]).tolist(),
        "habitat_normalized": velocity_command["action_args"],
        "habitat_linear_mps_from_configured_range": float(lower + (raw_lin + 1) / 2 * (upper - lower)),
        "mujoco_mpc_first_command": [lin_mps, yaw_rad_s],
    }

def main():
    config = yaml.safe_load((UPSTREAM / "habitat_server/configs/vlnce_r2r.yaml").read_text())
    habitat = config["habitat"]["task"]["actions"]["velocity_control"]
    lines = (ROOT / "gpu.log").read_text().splitlines()
    evidence = json.loads(ARCHIVE.read_text())
    assert lines[0] == evidence["docker_image_id"]
    assert "WIRE_CLEANUP one-off container absent" in lines
    rows = [json.loads(line.removeprefix("WIRE_CASE ")) for line in lines if line.startswith("WIRE_CASE ")]
    assert len(rows) == 24
    assert len({(r["task"], r["source"], r["case"], r["frame_count"]) for r in rows}) == 24
    for row in rows:
        data = VlnClient._response_data(json.dumps(row["response"]), "next")
        waypoints = np.array(VlnClient._parse_waypoints(data["actions"]))
        np.testing.assert_array_equal(waypoints, data["actions"]["actions"])
        assert waypoints.shape == (10, 3)
        deltas = diff_from_abs(waypoints)
        row["body_step_longitudinal_m"] = deltas[:, 0].tolist()
        row["consumer_diagnostic"] = probe_consumers(waypoints, data["waypoint_dt_s"], habitat)
        print(row["task"], row["source"], row["case"], row["frame_count"],
              "stop", data["stop"], "apos", data.get("pointing", {}).get("apos_state"),
              "dx_min_cm", round(min(deltas[:, 0])*100, 4),
              "end", np.round(waypoints[-1], 4),
              "mpc_cmd", np.round(row["consumer_diagnostic"]["mujoco_mpc_first_command"], 4))

    control = next(item for item in evidence["decoder_only"] if item["task"] == "vlnce")
    waypoints = np.array(VlnClient._parse_waypoints({"actions": control["waypoints"]}))
    diagnostic = probe_consumers(waypoints, 0.1, habitat)
    print("REVERSE DECODER CONTROL", diagnostic)
    summary = {
        "source_revision": evidence["upstream_revision"],
        "checkpoint_revision": evidence["checkpoint_revision"],
        "docker_image_id": evidence["docker_image_id"],
        "consumer_runtime": {"casadi": version("casadi"), "aiohttp": version("aiohttp"),
                             "numpy": version("numpy"), "pyyaml": version("pyyaml")},
        "habitat_r2r_config": habitat,
        "parsed_responses": rows,
        "negative_path_control": {"decoder_codes": control["codes"], "waypoints": control["waypoints"],
                                  "consumer_diagnostic": diagnostic},
    }
    (ROOT / "consumer-results.json").write_text(json.dumps(summary, indent=2) + "\n")

if __name__ == "__main__":
    main()
