"""Default offline contracts; fixtures below are not native/physics evidence."""

from dataclasses import asdict, replace
import math
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import pytest

from robot_runtime.puppypi_sim.authority import MotionAuthority
from robot_runtime.puppypi_sim.camera_mailbox import CameraMailbox
from robot_runtime.puppypi_sim.gait import create_backend, LocomotionFault, LEGS
from teach_and_find.config import Settings
from teach_and_find.sim.gazebo_device import GazeboControlGate, GazeboRobot
from teach_and_find.mobile.devices import RelayRobot


def test_furnished_scene_requires_pinned_assets_without_empty_scene_fallback(tmp_path):
    from robot_runtime.puppypi_sim.world_assets import copy_world, verify_assets

    root = Path(__file__).resolve().parents[1] / "robot_runtime"
    assets = root / "vendor/room_assets"
    verify_assets(assets)
    world = tmp_path / "world.sdf"
    copy_world("furnished_room_v1", world)
    # Every third-party include must resolve to actual vendored source locally.
    for uri in ET.parse(world).findall(".//include/uri"):
        if uri.text != "model://ground_plane":
            assert (assets / "models" / uri.text.removeprefix("model://") / "model.sdf").is_file()
    with pytest.raises(ValueError, match="Unknown Gazebo scene"):
        copy_world("missing-scene", world)
    copied = tmp_path / "vendor/room_assets"
    shutil.copytree(assets, copied)
    texture = next(copied.rglob("*.png"))
    texture.write_bytes(b"invalid texture")
    with pytest.raises(RuntimeError, match="hash mismatch"):
        copy_world("furnished_room_v1", world, root=tmp_path)
    texture.unlink()
    with pytest.raises(RuntimeError, match="asset is missing"):
        copy_world("furnished_room_v1", world, root=tmp_path)


def test_bridge_expiry_replay_and_rearm_are_explicit():
    authority = MotionAuthority(.3, .06, .6)
    authority.arm("first-epoch-123", 1., True)
    authority.drive("first-epoch-123", 1, .03, .2, 1.1)
    assert authority.tick(1.41) == (0, 0)
    with pytest.raises(ValueError, match="fresh"):
        authority.drive("first-epoch-123", 2, .03, 0, 1.42)
    authority.arm("second-epoch-123", 1.43, True)
    authority.drive("second-epoch-123", 1, 0, .2, 1.44)
    with pytest.raises(ValueError, match="replayed"):
        authority.drive("second-epoch-123", 1, 0, .2, 1.45)
    assert authority.tick(1.46) == (0, 0)
    assert authority.epoch is None
    with pytest.raises(ValueError):
        authority.arm("third-epoch-123", 1.5, False)


def clock(stamp):
    return {"schema_version": 1, "sim_stamp_ns": stamp,
            "capture_unix_ns": 10_000_000_000 + stamp,
            "clock_basis": "gazebo_render_callback_wall_clock"}


def test_camera_overload_is_bounded_and_stamp_pairing_never_reuses_image():
    box = CameraMailbox()
    for n in range(1000):
        box.image(n, "image-" + str(n))
    assert len(box.images) == 2 and box.replaced == 998
    assert box.clock(clock(1)) is None
    assert box.clock(clock(999))[1] == "image-999"
    assert box.latest[2]["sim_stamp_ns"] == 999
    assert box.age(11_000_000_999) == 1.0
    assert box.age(9_000_000_000) is None
    with pytest.raises(ValueError, match="reset/replay"):
        box.clock(clock(998))


class FixtureLeg:
    """Declared fake solver for domain failure tests only."""
    def forward(self, q):
        return (0, .05, -.1)

    def axis(self):
        return (0, 1, 0)

    def solve(self, q, target):
        raise RuntimeError("native failure fixture")


def test_required_solver_and_backend_failures_never_select_a_substitute():
    config = asdict(Settings().gazebo)
    for name in ["hiwonder_sdk", "typo"]:
        with pytest.raises(LocomotionFault):
            create_backend(name, config, {})
    backend = create_backend(config["backend"], config, {leg: FixtureLeg() for leg in LEGS})
    joints = {leg + "_joint" + str(n): .8 if n == 1 else 0 for leg in LEGS for n in (1, 2)}
    with pytest.raises(LocomotionFault, match="NATIVE_KINEMATICS_FAILED"):
        backend.step(.02, joints, .01, 10)
    assert backend.status()["fault"] and backend.status()["desired_velocity"] == [0, 0]
    with pytest.raises(LocomotionFault):
        backend.command(.02, 0, 10.1)


def test_host_rejects_inflight_motion_from_previous_arm_generation():
    device = GazeboRobot(Settings())
    calls = []
    device._rpc = calls.append
    gate = GazeboControlGate(Settings(), device)
    device.authorize = lambda epoch: setattr(device, "wanted_epoch", epoch)
    epoch = gate.arm("operator", gate.challenge(), ready=True)
    command = gate.drive("operator", epoch, 1, gate.challenge(), 1, 0, ready=True)
    assert command.pitch_rad == 0
    gate.stop()
    gate.arm("operator", gate.challenge(), ready=True)
    with pytest.raises(RuntimeError, match="Stale"):
        device.send_command(command)
    assert calls == [{"op": "halt"}]
    assert device.wanted_epoch is None
    with pytest.raises(ValueError, match="neutral posture"):
        device.send_command(replace(gate.command, height_cm=-5.5))
    assert calls[-1] == {"op": "halt"}
    device.close()


@pytest.mark.parametrize("value", [math.nan, math.inf, .07])
def test_invalid_bridge_velocity_revokes_epoch(value):
    authority = MotionAuthority(.3, .06, .6)
    authority.arm("test-epoch-1234", 1., True)
    with pytest.raises(ValueError):
        authority.drive("test-epoch-1234", 1, value, 0, 1.1)
    assert authority.epoch is None


def test_old_camera_status_cannot_revoke_an_arm_before_ack(monkeypatch):
    from types import SimpleNamespace
    device = GazeboRobot(Settings())
    old = SimpleNamespace(provenance={
        "simulation": {"profile": device.settings.gazebo.profile, "backend": device.settings.gazebo.backend,
                       "authority_epoch": None, "ready": True},
        "timestamp_basis": "gazebo_render_callback_wall_clock",
    })
    monkeypatch.setattr(RelayRobot, "read_frame", lambda self: old)
    def rpc(payload):
        # A camera request returns pre-arm metadata while the command ACK is pending.
        device.read_frame()
    device._rpc = rpc
    device.authorize("new-arm-epoch-123")
    assert device.wanted_epoch == "new-arm-epoch-123"
    # A request made after ACK must observe the new epoch or revoke authority.
    device.read_frame()
    assert device.wanted_epoch is None
    device.close()


def test_simulation_schema_migration_preserves_existing_confirmation_fk(tmp_path):
    import sqlite3
    from teach_and_find.storage import EvidenceStore, MIGRATIONS
    connection = sqlite3.connect(tmp_path / "assistant.sqlite3")
    connection.execute("PRAGMA foreign_keys=ON")
    for migration in MIGRATIONS[:-1]:
        for sql in migration:
            connection.execute(sql)
    connection.execute("INSERT INTO objects VALUES ('o','name','name','encoder',1,'t','t',NULL)")
    connection.execute("INSERT INTO observations VALUES ('obs','o','station','present','t','t','sha',1,1,'operator','synthetic','{}')")
    connection.execute("INSERT INTO scene_analyses VALUES ('a','t','synthetic','{}')")
    connection.execute("INSERT INTO scene_confirmations VALUES ('a',0,'obs')")
    connection.execute("PRAGMA user_version={}".format(len(MIGRATIONS) - 1))
    connection.commit()
    connection.close()
    with EvidenceStore(tmp_path) as store:
        assert store.db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert tuple(store.db.execute("SELECT * FROM scene_confirmations").fetchone()) == ('a', 0, 'obs')
        assert store.db.execute("SELECT mode FROM observations").fetchone()[0] == "synthetic"
        store.db.execute("UPDATE observations SET mode='simulation'")
        assert store.db.execute("SELECT mode FROM observations").fetchone()[0] == "simulation"


def test_acknowledged_unarmed_halt_closes_idle_command_channel():
    from teach_and_find.config import Settings
    from teach_and_find.sim.gazebo_device import GazeboRobot, GazeboControlGate
    class Channel:
        closed = False
        def close(self): self.closed = True
    cfg = Settings()
    device = GazeboRobot(cfg)
    channel = Channel()
    device.command_socket = channel
    calls = []
    device._rpc = calls.append
    gate = GazeboControlGate(cfg, device)
    device.send_command(gate.command)
    assert calls == [{'op': 'halt'}]
    assert channel.closed and device.command_socket is None
    assert device.wanted_epoch is None
