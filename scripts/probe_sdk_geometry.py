"""Guest-only original SDK kinematic samples, never physical or simulated motion."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from probe_vendor_sdk import original_geometry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--driver-hash", required=True)
    args = parser.parse_args()
    driver = Path("/original/puppy.py")
    if hashlib.sha256(driver.read_bytes()).hexdigest() != args.driver_hash:
        raise RuntimeError("Original geometry source changed")
    sys.path.insert(0, "/vendor")
    import numpy as np
    import HiwonderPuppy as sdk
    puppy = sdk.HiwonderPuppy(setServoPulse=lambda *a: None, servoParams=sdk.PWMServoParams(), dof="8")
    stance, convert = original_geometry(driver, np)
    holder = type("OriginalInputs", (), {"puppy": puppy, "stance": stance})()
    samples = []
    for ix, x in enumerate(np.linspace(-4, 4, 17)):
        for iz, z in enumerate(np.linspace(-5, -14, 19)):
            coords = np.array([[x]*4, [0]*4, [z]*4], dtype=float)
            joints = list(map(float, convert(holder, coords)))
            if not np.isfinite(joints).all():
                raise RuntimeError("Nonfinite upstream kinematic sample")
            samples.append({"coords_cm": coords.tolist(), "joints_rad": joints,
                            "split": "fit" if (ix + iz) % 2 == 0 else "validation"})
    neutral = np.array([[-.5]*4, [0]*4, [-10]*4], dtype=float)
    args.output.write_text(json.dumps({"schema_version": 1, "source": "actual_original_arm_sdk_static_ik_and_original_conversion",
        "sdk_sha256": hashlib.sha256(Path(sdk.__file__).read_bytes()).hexdigest(),
        "driver_sha256": args.driver_hash, "neutral_coords_cm": neutral.tolist(),
        "neutral_joints_rad": list(map(float, convert(holder, neutral))), "samples": samples}, indent=2))


if __name__ == "__main__":
    main()
