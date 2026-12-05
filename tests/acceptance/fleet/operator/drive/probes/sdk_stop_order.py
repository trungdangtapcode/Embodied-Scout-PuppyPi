"""Exercise Stop and re-Arm ordering against the original Hiwonder SDK guest."""

import argparse
from dataclasses import asdict, replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import mkdtemp
import time

from robot_runtime.puppypi_sim.authority import MotionAuthority
from robot_runtime.puppypi_sim.vendor_sdk import VendorSdkBackend
from teach_and_find.config import GazeboSettings
from vendor_sdk_runtime import start_guest, stop_guest


def exercise(backend, config, samples):
    authority = MotionAuthority(config.command_lease_s, config.maximum_forward_m_s,
                                config.maximum_yaw_rad_s)
    initial_joints = backend.metadata["initial"]["positions"]
    sampled_targets = {}

    def drive(epoch):
        now = time.monotonic()
        speed = config.manual_speed_cm_s / 100
        authority.arm(epoch, now, backend.ready)
        authority.drive(epoch, 1, speed, 0, now)
        backend.accept_command(f"{epoch}:1", speed, 0)

    def stop():
        authority.revoke("stop_or_transport_loss")
        backend.request_halt()

    def stage():
        now = time.monotonic()
        backend.command(*authority.tick(now), now)
        return now

    def sample(label, now, sampled_epoch):
        targets = backend.step(config.control_period_s, initial_joints, 0, now)
        sampled_targets[label] = sampled_epoch, targets
        observed = backend.latest
        receipt = {
            "stage": label,
            "request": backend.work,
            "target_active": targets.moving,
            "sequence": observed["sequence"],
            "snapshot_monotonic": observed["snapshot_monotonic"],
            "command_count": observed["command_count"],
            "stop_count": observed["stop_count"],
            "last_motion_stop": observed["last_motion_stop"],
            "stopped_joint_record": "accepted_pulse_monotonic_by_joint" in observed,
            "confirmed_halt": backend.confirmed_halt,
            "halt_pending_after_sample": backend.has_pending_halt(),
            "publication_allowed": authority.can_publish_targets(sampled_epoch, targets),
        }
        samples.append(receipt)
        return receipt

    def tick(label):
        return sample(label, stage(), authority.epoch)

    tick("initialize")
    drive("initial-drive-epoch")
    moving = tick("drive")
    stop()
    drive("second-drive-epoch")
    stopped = tick("stop-between-epochs")
    resumed = tick("drive-new-epoch")
    held = tick("hold-without-new-command")
    stop()
    drive("revoked-drive-epoch")
    stop()
    cancelled = tick("stop-again-before-sampling")
    idle = tick("idle-without-new-command")

    epoch = "prepared-drive-epoch"
    drive(epoch)
    before_late_stop = tick("drive-before-preparing-next-command")
    speed = config.manual_speed_cm_s / 100
    authority.drive(epoch, 2, speed, 0, time.monotonic())
    backend.accept_command(f"{epoch}:2", speed, 0)
    prepared_at = stage()
    stop()
    maintenance_receipt = "sdk-probe-maintenance-receipt"
    backend.request_halt(maintenance_receipt)
    halt_pending_before_claim = backend.has_pending_halt()
    drive("drive-after-late-stop")
    replaced = sample("stop-after-preparation-before-socket-claim", prepared_at, epoch)
    following = tick("new-epoch-after-replacing-prepared-command")
    superseded = ["drive-before-preparing-next-command", "idle-without-new-command"]
    rejected = {label: not authority.can_publish_targets(*sampled_targets[label]) for label in superseded}
    samples.append({"stage": "check-superseded-targets-after-rearm", "publication_rejected": rejected})

    def neutral(sequence, label):
        epoch = "drive-after-late-stop"
        authority.drive(epoch, sequence, 0, 0, time.monotonic())
        backend.accept_command(f"{epoch}:{sequence}", 0, 0)
        return tick(label)

    release = neutral(2, "moving-to-zero")
    idle_heartbeats = [neutral(sequence, "neutral-while-armed") for sequence in (3, 4)]
    stop()
    idle_stop = tick("explicit-stop-from-idle")

    failures = []
    if not moving["target_active"]:
        failures.append("The initial epoch did not activate SDK output")
    if (stopped["target_active"] or not stopped["stopped_joint_record"]
            or not stopped["last_motion_stop"] or stopped["stop_count"] <= moving["stop_count"]
            or stopped["command_count"] != moving["command_count"]):
        failures.append("The stopped SDK sample did not precede execution of the new epoch")
    if (not resumed["target_active"] or resumed["command_count"] != stopped["command_count"] + 1
            or resumed["stop_count"] != stopped["stop_count"]
            or held["command_count"] != resumed["command_count"]):
        failures.append("The new epoch did not execute exactly once after the stop sample")
    if (cancelled["target_active"] or idle["target_active"]
            or cancelled["stop_count"] <= held["stop_count"]
            or cancelled["command_count"] != held["command_count"]
            or idle["command_count"] != held["command_count"]):
        failures.append("A command from the second revoked epoch survived Stop")
    receipt = replaced["confirmed_halt"]
    if (replaced["target_active"] or replaced["command_count"] != before_late_stop["command_count"]
            or replaced["stop_count"] <= before_late_stop["stop_count"]
            or not receipt or receipt["request_id"] != maintenance_receipt
            or not halt_pending_before_claim or replaced["halt_pending_after_sample"]):
        failures.append("A prepared Forward survived Stop before the SDK socket claim")
    if not following["target_active"] or following["command_count"] != replaced["command_count"] + 1:
        failures.append("The late Stop did not preserve the newer epoch's Forward for the following sample")
    if not replaced["publication_allowed"] or not following["publication_allowed"]:
        failures.append("The bridge discarded a confirmed SDK halt at the epoch change")
    if not all(rejected.values()):
        failures.append("The bridge accepted a superseded moving or ordinary inactive SDK sample")
    if (release["target_active"] or release["command_count"] != following["command_count"] + 1
            or release["stop_count"] != following["stop_count"] + 1):
        failures.append("The neutral input did not stop motion through the original callback")
    if any(
        heartbeat["command_count"] != release["command_count"] or heartbeat["stop_count"] != release["stop_count"]
        for heartbeat in idle_heartbeats
    ):
        failures.append("An idle neutral heartbeat reexecuted the original zero callback")
    if (idle_stop["command_count"] != release["command_count"]
            or idle_stop["stop_count"] != release["stop_count"] + 1):
        failures.append("An explicit Stop from idle did not receive a new SDK zero acknowledgement")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--urdf", type=Path, required=True)
    args = parser.parse_args()
    urdf = args.urdf.read_bytes()
    artifacts = Path("runs")
    artifacts.mkdir(exist_ok=True)
    run = Path(mkdtemp(prefix="sdk-stop-order-", dir=artifacts)).resolve()
    print(f"Artifacts: {run}", flush=True)
    config = replace(GazeboSettings(), vendor_sdk_socket=str(run / "vendor-sdk.sock"))
    report = {"urdf": str(args.urdf), "urdf_sha256": sha256(urdf).hexdigest(), "samples": []}
    try:
        guest = start_guest(run, config.vendor_sdk_profile)
        try:
            backend = VendorSdkBackend(asdict(config), urdf.decode())
            try:
                report["failures"] = exercise(backend, config, report["samples"])
            finally:
                backend.close()
        finally:
            stop_guest(guest, run)
            (run / "vendor-sdk.sock").unlink(missing_ok=True)
    except Exception as error:
        report["error"] = repr(error)
        raise
    finally:
        (run / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    if report["failures"]:
        raise SystemExit("; ".join(report["failures"]))
    print("SDK stop order passed")


if __name__ == "__main__":
    main()
