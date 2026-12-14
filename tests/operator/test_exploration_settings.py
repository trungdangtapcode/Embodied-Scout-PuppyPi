"""The real operator routes and a disposable robot store, without models or hardware."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import sqlite3
from threading import Barrier

from fastapi.testclient import TestClient
import pytest

from teach_and_find.config import Settings
from teach_and_find.mobile.api import create_app
from teach_and_find.mobile.exploration_settings import ProfileStore
from teach_and_find.mobile.fleet.api import FleetRobot, create_fleet_app
from teach_and_find.mobile.runtime import OperatorRuntime

ROUTE = "/api/exploration/settings"


def operator(root, *, stream_hz=3.5):
    cfg = Settings()
    return TestClient(
        create_app(
            replace(
                cfg,
                assistant=replace(cfg.assistant, data_dir=str(root)),
                mobile=replace(
                    cfg.mobile, robot_mode="mock", pairing_token="settings-test"
                ),
                telemetry=replace(cfg.telemetry, enabled=False),
                waypoints=replace(
                    cfg.waypoints, enabled=False, actuation_enabled=False
                ),
                world_model=replace(
                    cfg.world_model, enabled=False, stream_hz=stream_hz
                ),
            )
        )
    )


def pair(client):
    assert client.post("/api/session", json={"token": "settings-test"}).is_success


def current(client):
    response = client.get(ROUTE)
    assert response.is_success and response.headers["cache-control"] == "no-store"
    return {k: response.json()[k] for k in ("schema_version", "revision", "settings")}


def test_invalid_deployment_defaults_cannot_commit_a_draft_before_error(tmp_path):
    with operator(tmp_path, stream_hz=0.25) as tab:
        pair(tab)
        snapshot = current(tab)
        assert snapshot["settings"]["mapping"]["stream_hz"] == 0.25
        assert tab.put(ROUTE, json=snapshot).is_success
        saved = current(tab)
    with operator(tmp_path, stream_hz=0.001) as tab:
        pair(tab)
        assert tab.get(ROUTE).json()["error"]["code"] == "EXPLORATION_DEFAULTS"
        assert tab.put(ROUTE, json=saved).status_code == 503
    with operator(tmp_path, stream_hz=60.0) as tab:
        pair(tab)
        assert current(tab) == saved
        assert tab.get(ROUTE).json()["defaults"]["mapping"]["stream_hz"] == 60.0


def test_scoped_settings_restart_conflict_and_permissions(tmp_path):
    kit = tmp_path / "kit"
    with operator(kit) as tab:
        assert tab.get(ROUTE).status_code == 401
        pair(tab)
        snapshot = current(tab)
        assert snapshot["settings"]["mapping"]["stream_hz"] == 3.5
        snapshot["settings"]["vla"]["max_loops"] = 37
        snapshot["settings"]["exploration"]["target_coverage"] = 0.73
        assert (
            tab.put(
                ROUTE, json=snapshot, headers={"Origin": "https://other.invalid"}
            ).status_code
            == 403
        )
        assert tab.delete("/api/session").is_success
        assert tab.put(ROUTE, json=snapshot).status_code == 401
        pair(tab)
        updated = tab.put(ROUTE, json=snapshot)
        assert updated.is_success
        assert updated.json()["revision"] == snapshot["revision"] + 1
        assert updated.json()["settings"] == snapshot["settings"]
        assert tab.get("/api/waypoints/backend").json()["code"] == "WAYPOINT_DISABLED"
        assert not tab.get("/api/world-model").json()["local"]["enabled"]
        assert not tab.get("/api/state").json()["control"]["armed"]

    with operator(kit) as reopened:
        pair(reopened)
        assert current(reopened)["settings"] == snapshot["settings"]
        assert reopened.put(ROUTE, json=snapshot).status_code == 409
        assert current(reopened)["revision"] == updated.json()["revision"]
    with operator(tmp_path / "another") as other:
        pair(other)
        assert current(other)["revision"] == 0
        assert current(other)["settings"]["vla"]["max_loops"] != 37


def test_invalid_settings_cannot_change_stored_revision_or_privileges(tmp_path):
    with operator(tmp_path) as client:
        pair(client)
        before = current(client)
        for key, value in (
            ("vla.max_loops", 0),
            ("vla.max_loops", 2.5),
            ("vla.max_loops", True),
            ("vla.actuation_enabled", True),
            ("vla.inference_hz", 0.15),
            ("vla.inference_hz", "0.5"),
            ("vla.max_loops_per_target", -1),
            ("vla.model", "unknown"),
            ("vla.preserve_history", 1),
            ("vla.max_retries", 11),
            ("mapping.backend", "unknown"),
            ("mapping.stream_hz", 0),
            ("exploration.target_coverage", 95),
            ("exploration.max_duration_s", 0),
            ("multi_agent.max_agents", 1),
            ("multi_agent.enabled", "false"),
        ):
            draft = current(client)
            group, name = key.split(".")
            draft["settings"][group][name] = value
            response = client.put(ROUTE, json=draft)
            assert response.status_code == 422, (key, response.text)
        assert client.put(ROUTE, json=dict(before, schema_version=2)).status_code == 422
        assert client.put(ROUTE, json=dict(before, settings={})).status_code == 422
        assert current(client) == before


def test_two_browsers_racing_the_same_revision_keep_exactly_one_save(tmp_path):
    with operator(tmp_path) as client:
        pair(client)
        first, second = current(client), current(client)
        rendezvous = Barrier(2)

        def update(draft, loops):
            draft["settings"]["vla"]["max_loops"] = loops
            rendezvous.wait(timeout=3)
            return client.put(ROUTE, json=draft)

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(update, (first, second), (301, 302)))
        assert sorted(item.status_code for item in results) == [200, 409]
        winner = next(item.json() for item in results if item.is_success)
        assert current(client)["settings"] == winner["settings"]


@pytest.mark.parametrize("damage", ["unknown-version", "invalid-record"])
def test_corrupt_or_newer_store_does_not_silently_reset(tmp_path, damage):
    with operator(tmp_path) as client:
        pair(client)
        snapshot = current(client)
        assert client.put(ROUTE, json=snapshot).is_success
        with sqlite3.connect(ProfileStore(tmp_path).path) as db:
            if damage == "unknown-version":
                db.execute("PRAGMA user_version=12")
            else:
                db.execute("UPDATE profile SET body='{}'")
        assert client.get(ROUTE).status_code == 503
        assert client.put(ROUTE, json=snapshot).status_code == 503


def test_first_read_race_creates_only_one_schema(tmp_path):
    barrier = Barrier(6)

    def read(_):
        store = ProfileStore(tmp_path)
        barrier.wait(timeout=3)
        return store.read()

    with ThreadPoolExecutor(max_workers=6) as pool:
        snapshots = list(pool.map(read, range(6)))
    assert {item.revision for item in snapshots} == {0}
    assert len({item.model_dump_json() for item in snapshots}) == 1


def test_fleet_one_session_two_robots_keep_separate_profiles(tmp_path):
    # Route test only. The static directory is never served to a browser here.
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").touch()
    cfg = Settings()
    cfg = replace(
        cfg,
        mobile=replace(
            cfg.mobile,
            robot_mode="mock",
            pairing_token="settings-test",
            static_dir=str(static),
        ),
        telemetry=replace(cfg.telemetry, enabled=False),
    )
    robots = [
        FleetRobot(
            name,
            name,
            OperatorRuntime(
                replace(
                    cfg, assistant=replace(cfg.assistant, data_dir=str(tmp_path / name))
                )
            ),
        )
        for name in ("north", "south")
    ]
    app = create_fleet_app(cfg, robots, stop_deadline_s=2)
    north = "/api/robots/north/exploration/settings"
    south = "/api/robots/south/exploration/settings"
    with TestClient(app) as client:
        assert client.get(north).status_code == 401
        pair(client)
        snapshot = client.get(north).json()
        original = client.get(south).json()
        snapshot["settings"]["vla"]["max_loops"] = 49
        body = {
            key: snapshot[key] for key in ("schema_version", "revision", "settings")
        }
        assert client.put(north, json=body).is_success
        assert client.get(north).json()["settings"]["vla"]["max_loops"] == 49
        assert client.get(south).json() == original
        assert client.get(south).headers["cache-control"] == "no-store"
