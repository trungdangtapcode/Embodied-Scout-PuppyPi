"""Run the actual vendor SDK in its compatible interpreter; no physical I/O.

This diagnostic records original controller outputs. It is not a native x86 port,
an alternative gait, a Gazebo integration or physical locomotion acceptance.
"""

import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics
import sys
import threading
import time
from types import SimpleNamespace


# The joystick profile keeps puppy.py's boot gait (GaitConfig = GaitConfigFast.copy());
# its original VelocityAutogaitFun then derives timing from the commanded speed.
SDK_GAIT_PROFILES = {"stand-slow": "GaitConfigSlow", "stand-fast": "GaitConfigFast",
                     "joystick-autogait": "GaitConfigFast"}
SDK_CALLBACK_NAMES = ("VelocityFun", "VelocityAutogaitFun")

def original_profile(path, np, profile):
    """Select named upstream constants, with no replacement values or fallback."""
    if profile not in SDK_GAIT_PROFILES:
        raise ValueError("Unknown original SDK gait profile: " + str(profile))
    constants = original_constants(path, np)
    gait_name = SDK_GAIT_PROFILES[profile]
    prefix = "original_joystick_autogait_" if profile == "joystick-autogait" else "original_"
    return constants["Stand"], constants[gait_name], "{}Stand_{}_v1".format(prefix, gait_name)


def original_constants(path, np=None):
    """Execute only the acquired demo's original constant-setting statements."""
    tree = ast.parse(path.read_text())
    nodes = [n for n in tree.body if isinstance(n, ast.Assign) or (
        isinstance(n, ast.If) and (
            isinstance(n.test, ast.Name) and n.test.id == "with_arm"
            or isinstance(n.test, ast.Compare) and isinstance(n.test.left, ast.Name)
            and n.test.left.id == "gait"))]
    namespace = {"math": math, "np": np}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), namespace)
    return namespace


def original_joint_conversion(path):
    """Execute the acquired driver's exact servo-angle -> Gazebo polynomial."""
    tree = ast.parse(path.read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PUPPY")
    pub = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "pub")
    loop = next(n for n in pub.body if isinstance(n, ast.While))
    branch = next(n for n in loop.body if isinstance(n, ast.If) and isinstance(n.test, ast.BoolOp))
    conversion = next(n for n in branch.body if isinstance(n, ast.For))
    conversion.body = [next(n for n in conversion.body if isinstance(n, ast.If)
                            and isinstance(n.test, ast.Compare))]
    fn = ast.parse("def convert(data):\n    data = list(data)\n").body[0]
    fn.body += [conversion, ast.Return(value=ast.Name(id="data", ctx=ast.Load()))]
    namespace = {}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])), str(path), "exec"), namespace)
    return namespace["convert"]


def original_geometry(path, np):
    """Original stance and IK + conversion for unfiltered diagnostic comparison."""
    tree = ast.parse(path.read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PUPPY")
    stance = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "stance")
    pub = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "pub")
    loop = next(n for n in pub.body if isinstance(n, ast.While))
    branch = next(n for n in loop.body if isinstance(n, ast.If) and isinstance(n.test, ast.BoolOp))
    fn = ast.parse("def joint_targets(self, coord):\n    pass\n").body[0]
    fn.body = branch.body[:2] + ast.parse("return convert(data)").body
    namespace = {"np": np, "convert": original_joint_conversion(path)}
    module = ast.fix_missing_locations(ast.Module(body=[stance, fn], type_ignores=[]))
    exec(compile(module, str(path), "exec"), namespace)
    return namespace["stance"], namespace["joint_targets"]


def original_velocity_callback(path, np, pose, name="VelocityFun", gait=None):
    """Run the exact vendor callback; replace only its debug logging I/O.

    VelocityAutogaitFun mutates puppy.py's module-level GaitConfig dict, so it
    receives a private copy of the selected original gait constants.
    """
    if name not in SDK_CALLBACK_NAMES:
        raise ValueError("Unsupported original velocity callback: " + str(name))
    tree = ast.parse(path.read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PUPPY")
    callback = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == name)
    ns = {"np": np, "PuppyPose": pose, "rospy": SimpleNamespace(logdebug=lambda msg: None)}
    if name == "VelocityAutogaitFun":
        if gait is None:
            raise ValueError("VelocityAutogaitFun requires the original gait constants")
        ns["GaitConfig"] = dict(gait)
    exec(compile(ast.Module(body=[callback], type_ignores=[]), str(path), "exec"), ns)
    return ns[name]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, required=True)
    parser.add_argument("--driver", type=Path, required=True)
    parser.add_argument("--demo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=1.5)
    parser.add_argument("--profile", choices=["demo", *SDK_GAIT_PROFILES], required=True)
    parser.add_argument("--repeat-command-s", type=float)
    parser.add_argument("--original-velocity-callback", action="store_true")
    args = parser.parse_args()
    if not .5 <= args.seconds <= 5:
        parser.error("Each diagnostic case must last between 0.5 and 5 seconds")
    if args.repeat_command_s is not None and not .02 <= args.repeat_command_s <= 1:
        parser.error("Repeated command period must be within 0.02..1 second")
    sources = {name: {"path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
               for name, p in (("sdk", args.sdk), ("driver", args.driver), ("demo", args.demo))}
    sys.path.insert(0, str(args.sdk.parent))
    import numpy as np
    import HiwonderPuppy as sdk
    if Path(sdk.__file__).resolve() != args.sdk.resolve():
        raise RuntimeError("Imported SDK does not match selected binary")
    constants = original_constants(args.demo)
    stance, joint_targets = original_geometry(args.driver, np)
    calls, failures = [], []
    lock = threading.Lock()

    def servo_sink(id, pulse, use_time):
        # Explicit virtual actuator recording, with bounded retention. No board,
        # GPIO, serial, network or simulator body state is written here.
        with lock:
            if len(calls) >= 100000:
                raise RuntimeError("Virtual actuator output budget exceeded")
            calls.append((time.monotonic(), int(id), float(pulse), float(use_time)))

    threading.excepthook = lambda info: failures.append(repr(info.exc_value))
    puppy = sdk.HiwonderPuppy(setServoPulse=servo_sink, servoParams=sdk.PWMServoParams(), dof="8")
    puppy.imu = None  # Same explicitly selected setting as the captured Pi driver.
    holder = type("OriginalGeometryInputs", (), {"puppy": puppy, "stance": stance})()
    if args.profile == "demo":
        pose, gait = constants["PuppyPose"], constants["GaitConfig"]
    else:
        pose, gait, _ = original_profile(args.driver, np, args.profile)
    velocity_callback = original_velocity_callback(args.driver, np, pose)
    def move(speed):
        if args.original_velocity_callback:
            velocity_callback(holder, SimpleNamespace(x=speed, y=0., yaw_rate=0.))
        else:
            puppy.move(x=speed, y=0., yaw_rate=0.)
    result = {"scope": "Actual unchanged ARM SDK under CPU emulation; virtual actuator recording only",
              "native_x86_port": False, "sources": sources, "interpreter": sys.version,
              "guest_machine": platform.machine(), "numpy_version": np.__version__,
              "profile": {"name": args.profile, "pose": pose, "gait": gait}, "cases": [],
              "original_velocity_callback": args.original_velocity_callback,
              "repeat_command_s": args.repeat_command_s,
              "physical_translation": "UNTESTED", "gazebo_integration": "UNTESTED"}
    try:
        puppy.stance_config(stance(None, pose["stance_x"], pose["stance_y"], pose["height"], pose["x_shift"]), pose["pitch"], pose["roll"])
        puppy.gait_config(**gait)
        puppy.start()
        puppy.move_stop(servo_run_time=100)
        time.sleep(.2)
        for speed in [0., 1.2, 2., float(constants["PuppyMove"]["x"])]:
            puppy.move_stop(servo_run_time=100)
            time.sleep(.15)
            with lock:
                initial = len(calls)
            frames = []
            started = time.monotonic()
            move(speed)
            next_command = started + (args.repeat_command_s or args.seconds + 1)
            command_count = 1
            while time.monotonic() - started < args.seconds:
                work = time.monotonic()
                if args.repeat_command_s is not None and work >= next_command:
                    move(speed)
                    command_count += 1
                    next_command = work + args.repeat_command_s
                coords = puppy.get_coord().copy()
                angles = joint_targets(holder, coords)
                if not np.isfinite(coords).all() or not np.isfinite(angles).all():
                    raise RuntimeError("Nonfinite original controller output")
                frames.append({"at_s": work - started, "coords_cm": coords.tolist(),
                               "original_joint_targets_rad": list(map(float, angles))})
                time.sleep(max(0., .02 - (time.monotonic() - work)))
            puppy.move_stop(servo_run_time=100)
            with lock:
                samples = list(calls[initial:])
            values = np.array([f["coords_cm"] for f in frames])
            gaps = [b["at_s"] - a["at_s"] for a, b in zip(frames, frames[1:])]
            result["cases"].append({"x_cm_s": speed, "duration_s": time.monotonic() - started,
                "samples": frames, "virtual_servo_calls": samples, "command_count": command_count,
                "foot_x_peak_to_peak_cm": np.ptp(values[:, 0, :], axis=0).tolist(),
                "foot_z_peak_to_peak_cm": np.ptp(values[:, 2, :], axis=0).tolist(),
                "sample_gap_max_s": max(gaps) if gaps else None,
                "sample_gap_median_s": statistics.median(gaps) if gaps else None})
            if failures:
                raise RuntimeError("Original SDK worker failed: " + repr(failures))
        result["execution"] = "PASS_CONTROLLER_OUTPUT_ONLY"
    except Exception as error:
        result["execution"] = "FAIL"
        result["error"] = repr(error)
        raise
    finally:
        puppy.move_stop(servo_run_time=100)
        puppy.end()
        result["worker_errors"] = failures
        args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"execution": result["execution"], "native_x86_port": False,
                      "cases": [{k: v for k, v in c.items() if k not in {"samples", "virtual_servo_calls"}}
                                for c in result["cases"]]}), flush=True)


if __name__ == "__main__":
    main()
