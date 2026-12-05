"""Pause the disposable guest immediately after its original velocity callback."""

import json
from pathlib import Path
import sys
import time


def prepare(profile):
    path = profile / "services.json"
    services = json.loads(path.read_text())
    guest = services["services"]["sdk"]
    if guest["command"][1] != "/runner.py":
        raise RuntimeError("Expected the original, owned SDK guest command.")
    guest["command"][1] = "/pause-after-velocity.py"
    guest["volumes"].append({"type": "bind", "source": str(Path(__file__).resolve()),
                             "target": "/pause-after-velocity.py", "read_only": True})
    path.write_text(json.dumps(services, indent=2) + "\n")


def run_guest():
    import runner

    marker = Path("/out/acceptance-pause-after-velocity")
    receipt = marker.with_suffix(".json")
    release = marker.with_suffix(".resume")

    class PausingController(runner.VendorController):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            original_velocity = self.velocity

            def velocity(holder, command):
                original_velocity(holder, command)
                if not (command.x or command.y or command.yaw_rate):
                    return
                try:
                    marker.unlink()
                except FileNotFoundError:
                    return
                pending = receipt.with_suffix(".partial")
                pending.write_text(json.dumps({"after_velocity_monotonic": time.monotonic(),
                                               "forward_cm_s": command.x}) + "\n")
                pending.replace(receipt)
                deadline = time.monotonic() + 4
                while not release.exists():
                    if time.monotonic() >= deadline:
                        raise RuntimeError("The acceptance hook was not released.")
                    time.sleep(.005)

            self.velocity = velocity

    runner.VendorController = PausingController
    runner.main()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--prepare":
        prepare(Path(sys.argv[2]))
    else:
        run_guest()
