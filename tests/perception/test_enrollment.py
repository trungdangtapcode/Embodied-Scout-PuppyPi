"""Registration domain/API invariants. Explicit fixture masks are not model evidence."""

from dataclasses import replace
import hashlib
import json
import time

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from teach_and_find.config import Settings
from teach_and_find.registration.service import EnrollmentService, profile
from teach_and_find.registration.worker import EnrollmentRunner
from teach_and_find.errors import AssistantError
from teach_and_find.library import build_library
from teach_and_find.mobile.api import create_app
from teach_and_find.storage import EvidenceStore


@pytest.fixture
def setup(tmp_path):
    cfg = Settings()
    cfg = replace(
        cfg,
        assistant=replace(cfg.assistant, data_dir=str(tmp_path)),
        enrollment=replace(cfg.enrollment, enabled=True),
    )
    with EvidenceStore(tmp_path) as store:
        svc = EnrollmentService(store, cfg)
        with store.db:
            store.db.execute(
                "INSERT INTO enrollment_worker VALUES(1,1,?,'ready',?,NULL)",
                (time.time(), json.dumps(profile(cfg.enrollment))),
            )
        yield cfg, store, svc


def sample():
    image = np.full((72, 96, 3), 70, np.uint8)
    image[20:50, 25:65] = (50, 100, 180)
    return cv2.imencode(".jpg", image)[1].tobytes()


def fixture_infer(payload, prompt, cache_key):
    from teach_and_find.registration.service import png

    mask = np.zeros((72, 96), np.uint8)
    mask[20:50, 25:65] = 255
    return {
        "candidates": [
            {
                "mask": png(mask),
                "model_mask_quality_score": 0.7,
                "foreground_pixels": 1200,
                "bbox": [25, 20, 65, 50],
            }
        ],
        "logits": b"explicit-unit-test-logits-fixture",
        "metrics": {"total_s": 0.001},
        "provenance": {"method": "explicit_unit_test_fixture_not_model"},
    }


def prepared(cfg, store, svc, key="test"):
    draft = svc.create("alice", key, "synthetic")
    draft = svc.capture(
        draft["id"],
        "alice",
        draft["revision"],
        sample(),
        {
            "kind": "camera_exact_jpeg",
            "mode": "synthetic",
            "frame_id": "test:1",
            "captured_at": "2026-11-04T00:00:00Z",
        },
    )
    draft = svc.select(
        draft["id"],
        "alice",
        draft["revision"],
        draft["image"]["id"],
        [],
        [],
        [20, 10, 70, 60],
    )
    EnrollmentRunner(cfg, fixture_infer).tick(store)
    return svc.detail(draft["id"], "alice")


def approve(svc, draft):
    return svc.approve(draft["id"], "alice", draft["revision"], draft["job"]["id"], 0)


def test_registration_persists_lineage_gallery_and_idempotent_commit(setup):
    cfg, store, svc = setup
    draft = approve(svc, prepared(cfg, store, svc))
    obj = svc.commit(
        draft["id"], "alice", draft["revision"], "Orange case", "commit", True
    )
    assert obj["gallery_revision"] == 1
    lineage = obj["references"][0]["lineage"]
    assert lineage["identity_source"] == "operator"
    assert lineage["angle_deg"] is None
    assert lineage["source"]["source_jpeg_sha"] == hashlib.sha256(sample()).hexdigest()
    assert svc.blob(lineage["mask_sha"])[1] == "image/png"
    again = svc.commit(
        draft["id"], "alice", draft["revision"], "Orange case", "commit", True
    )
    assert again["id"] == obj["id"]
    assert store.db.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
    with EvidenceStore(cfg.assistant.data_dir) as reopened:
        assert (
            build_library(reopened, cfg).get(obj["id"])["references"][0]["lineage"]
            == lineage
        )


def test_wrong_owner_stale_revision_and_unknown_profile_fail(setup):
    cfg, store, svc = setup
    draft = svc.create("alice", "one", "synthetic")
    with pytest.raises(AssistantError, match="own"):
        svc.detail(draft["id"], "bob")
    with pytest.raises(AssistantError, match="changed"):
        svc.capture(draft["id"], "alice", 9, sample(), {"mode": "synthetic"})
    with pytest.raises(AssistantError, match="Another"):
        svc.create("bob", "two", "synthetic")
    assert svc.create("alice", "one", "synthetic")["id"] == draft["id"]


def test_full_prompt_replacement_and_old_result_cannot_publish(setup):
    cfg, store, svc = setup
    draft = prepared(cfg, store, svc)
    draft = svc.select(
        draft["id"],
        "alice",
        draft["revision"],
        draft["image"]["id"],
        [[30, 30]],
        [1],
        None,
    )
    draft = svc.select(
        draft["id"],
        "alice",
        draft["revision"],
        draft["image"]["id"],
        [[30, 30], [70, 60]],
        [1, 0],
        None,
    )
    assert draft["replacements"] == 1
    assert (
        store.db.execute(
            "SELECT COUNT(*) FROM enrollment_jobs WHERE status='pending'"
        ).fetchone()[0]
        == 1
    )

    def race(payload, prompt, key):
        svc.cancel(draft["id"], "alice")
        return fixture_infer(payload, prompt, key)

    EnrollmentRunner(cfg, race).tick(store)
    assert svc.detail(draft["id"], "alice")["job"]["result"] is None
    assert svc.detail(draft["id"], "alice")["status"] == "cancelled"


def test_model_failure_produces_no_mask_and_no_registration(setup):
    cfg, store, svc = setup
    draft = prepared(cfg, store, svc)
    draft = svc.select(
        draft["id"],
        "alice",
        draft["revision"],
        draft["image"]["id"],
        [],
        [],
        [0, 0, 40, 50],
    )

    def fail(*args):
        raise AssistantError("SAM_CHECKPOINT_MISSING", "Required checkpoint removed.")

    with pytest.raises(AssistantError, match="removed"):
        EnrollmentRunner(cfg, fail).tick(store)
    failed = svc.detail(draft["id"], "alice")
    assert failed["job"]["result"] is None
    assert failed["job"]["error"]["code"] == "SAM_CHECKPOINT_MISSING"
    with pytest.raises(AssistantError):
        approve(svc, failed)


def test_true_append_and_gallery_conflict_preserve_existing_views(setup):
    cfg, store, svc = setup
    first = approve(svc, prepared(cfg, store, svc, "first"))
    obj = svc.commit(first["id"], "alice", first["revision"], "Case", "first", True)
    second = approve(svc, prepared(cfg, store, svc, "second"))
    with pytest.raises(AssistantError, match="changed"):
        svc.commit(
            second["id"],
            "alice",
            second["revision"],
            "Case",
            "second",
            True,
            obj["id"],
            5,
        )
    assert svc.detail(second["id"], "alice")["status"] == "editing"
    assert len(build_library(store, cfg).get(obj["id"])["references"]) == 1
    updated = svc.commit(
        second["id"], "alice", second["revision"], "Case", "second", True, obj["id"], 1
    )
    assert len(updated["references"]) == 2
    assert updated["gallery_revision"] == 2
    assert updated["references"][0]["lineage"] == obj["references"][0]["lineage"]


def test_duplicate_name_rolls_back_registration_transaction(setup):
    cfg, store, svc = setup
    library = build_library(store, cfg)
    library.teach("Existing", [np.ones((20, 20, 3), np.uint8)])
    draft = approve(svc, prepared(cfg, store, svc))
    with pytest.raises(AssistantError, match="already uses"):
        svc.commit(draft["id"], "alice", draft["revision"], "Existing", "commit", True)
    assert svc.detail(draft["id"], "alice")["status"] == "editing"
    assert len(library.list()) == 1


def test_invalid_prompts_quota_and_expired_draft(setup):
    cfg, store, svc = setup
    draft = prepared(cfg, store, svc)
    with pytest.raises(AssistantError, match="inside"):
        svc.select(
            draft["id"],
            "alice",
            draft["revision"],
            draft["image"]["id"],
            [[-1, 2]],
            [1],
            None,
        )
    small = replace(cfg, enrollment=replace(cfg.enrollment, evidence_bytes=1))
    with pytest.raises(AssistantError, match="budget"):
        EnrollmentService(store, small).capture(
            draft["id"], "alice", draft["revision"], sample(), {"mode": "synthetic"}
        )
    with store.db:
        store.db.execute(
            "UPDATE enrollment_drafts SET expires_at=0 WHERE id=?", (draft["id"],)
        )
    svc.expire()
    assert svc.detail(draft["id"], "alice")["status"] == "expired"


def test_api_exact_capture_pause_resume_blocks_arm_and_replay_deletion(setup):
    cfg, store, _ = setup
    app = create_app(cfg)
    with TestClient(app) as client:
        client.post(
            "/api/session", json={"token": app.state.sessions.token}
        ).raise_for_status()
        deadline = time.monotonic() + 3
        while not app.state.runtime.status()["camera"]["fresh"]:
            assert time.monotonic() < deadline
            time.sleep(0.02)
        state = client.get("/api/state").json()
        capture = client.post(
            "/api/captures", json={"frame_id": state["camera"]["frame_id"]}
        ).json()
        client.post("/api/stop").raise_for_status()
        assert app.state.runtime.motion_stopped.wait(1)
        draft = client.post("/api/enrollments", json={"request_key": "api"}).json()
        frozen = client.post(
            f"/api/enrollments/{draft['id']}/captures",
            json={"revision": draft["revision"], "capture_id": capture["id"]},
        )
        frozen.raise_for_status()
        draft = frozen.json()
        assert app.state.runtime.enrollment_active.is_set()
        client.delete("/api/recordings/" + capture["id"]).raise_for_status()
        assert (
            client.get(
                "/api/enrollments/blobs/" + draft["image"]["canonical_sha"]
            ).status_code
            == 200
        )
        with pytest.raises(AssistantError, match="Pause"):
            app.state.runtime.arm("alice", "", "")
        client.post(f"/api/enrollments/{draft['id']}/pause").raise_for_status()
        assert not app.state.runtime.enrollment_active.is_set()
        client.post(f"/api/enrollments/{draft['id']}/resume").raise_for_status()
        assert app.state.runtime.enrollment_active.is_set()
        with store.db:
            store.db.execute("UPDATE enrollment_drafts SET expires_at=0 WHERE id=?", (draft["id"],))
        client.get("/api/enrollments").raise_for_status()
        assert not app.state.runtime.enrollment_active.is_set()
        assert client.get(f"/api/enrollments/{draft['id']}").json()["status"] == "expired"
        client.delete(f"/api/enrollments/{draft['id']}").raise_for_status()
        assert not app.state.runtime.enrollment_active.is_set()


def test_reset_and_removal_cannot_reapprove_stale_mask(setup):
    cfg, store, svc = setup
    draft = approve(svc, prepared(cfg, store, svc))
    removed = svc.remove_view(draft["id"], "alice", draft["revision"], 0)
    assert not removed["views"]
    with pytest.raises(AssistantError, match="current completed"):
        svc.approve(
            removed["id"], "alice", removed["revision"], removed["job"]["id"], 0
        )
    reset = svc.reset(removed["id"], "alice", removed["revision"])
    assert reset["revision"] > reset["job"]["revision"]


def test_draft_byte_limit_includes_model_outputs_and_storage_corruption(setup):
    cfg, store, svc = setup
    draft = prepared(cfg, store, svc)
    used = svc.draft_bytes(draft["id"])
    small = replace(cfg, enrollment=replace(cfg.enrollment, evidence_bytes=used))
    draft = svc.select(
        draft["id"],
        "alice",
        draft["revision"],
        draft["image"]["id"],
        [],
        [],
        [0, 0, 50, 50],
    )
    assert EnrollmentRunner(small, fixture_infer).tick(store)
    assert (
        svc.detail(draft["id"], "alice")["job"]["error"]["code"] == "ENROLLMENT_QUOTA"
    )
    sha = draft["image"]["canonical_sha"]
    with store.db:
        store.db.execute(
            "UPDATE enrollment_blobs SET payload=? WHERE sha=?", (b"corrupt", sha)
        )
    with pytest.raises(AssistantError, match="digest"):
        svc.blob(sha)


def test_host_restart_retains_draft_for_same_device_after_repairing(setup):
    cfg, store, _ = setup
    old_app = create_app(cfg)
    with TestClient(old_app) as client:
        client.post(
            "/api/session", json={"token": old_app.state.sessions.token}
        ).raise_for_status()
        client.post("/api/stop").raise_for_status()
        assert old_app.state.runtime.motion_stopped.wait(1)
        created = client.post(
            "/api/enrollments", json={"request_key": "restart"}
        ).json()
        owner = client.cookies.get("puppypi_registration_owner")
    app = create_app(cfg)
    with TestClient(app) as client:
        client.cookies.set("puppypi_registration_owner", owner)
        client.post(
            "/api/session", json={"token": app.state.sessions.token}
        ).raise_for_status()
        client.post("/api/stop").raise_for_status()
        assert app.state.runtime.motion_stopped.wait(1)
        rows = client.get("/api/enrollments").json()["drafts"]
        assert any(d["id"] == created["id"] and d["status"] == "paused" for d in rows)
        resumed = client.post(f"/api/enrollments/{created['id']}/resume")
        resumed.raise_for_status()
        assert resumed.json()["status"] == "editing"


def test_sam_verifier_fails_before_importing_model_when_source_missing(tmp_path):
    from teach_and_find.perception.sam_image import SamImageModel

    with pytest.raises(AssistantError) as error:
        SamImageModel(tmp_path / "missing-source", tmp_path / "missing.pt")
    assert error.value.code == "SAM_SOURCE_MISSING"


def test_discarded_cleanup_preserves_registered_evidence_and_drops_late_output(setup):
    cfg, store, svc = setup
    draft = approve(svc, prepared(cfg, store, svc, "saved"))
    obj = svc.commit(draft["id"], "alice", draft["revision"], "Saved", "save", True)
    retained = obj["references"][0]["lineage"]["source"]["canonical_sha"]
    pending = prepared(cfg, store, svc, "pending")
    pending = svc.select(
        pending["id"],
        "alice",
        pending["revision"],
        pending["image"]["id"],
        [],
        [],
        [5, 5, 50, 60],
    )

    def race(payload, prompt, key):
        svc.cancel(pending["id"], "alice")
        assert svc.purge_discarded("alice")["removed_drafts"] == 1
        return fixture_infer(payload, prompt, key)

    assert EnrollmentRunner(cfg, race).tick(store)
    assert svc.blob(retained)[1] == "image/png"
    assert (
        build_library(store, cfg).get(obj["id"])["references"][0]["lineage"]["source"][
            "canonical_sha"
        ]
        == retained
    )
