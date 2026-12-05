"""Operator rasterization and immutable lineage; fixtures are not model evidence."""

from dataclasses import replace
import io
import json

import numpy as np
import pytest
from PIL import Image

from teach_and_find.registration.mask_editing import (
    MaskEditingService,
    load_prior,
    raster_edit,
)
from teach_and_find.registration.worker import EnrollmentRunner
from teach_and_find.errors import AssistantError
from teach_and_find.perception.sam_image import SAM_REVISION, SAM_WEIGHT_SHA
from test_enrollment import setup, prepared, approve, fixture_infer  # noqa: F401


def operation(tool="lasso", mode="replace", **kw):
    return {
        "tool": tool,
        "mode": mode,
        "points": [[30, 25], [55, 25], [55, 45], [30, 45]],
        "radius": 4,
        "tolerance": 10,
        **kw,
    }


def edit(svc, draft, op):
    return MaskEditingService(svc).apply(
        draft["id"],
        "alice",
        draft["revision"],
        draft["image"]["id"],
        draft["job"]["id"],
        0,
        op,
    )


def test_edit_undo_save_and_cleanup_keep_original_evidence(setup):
    cfg, store, svc = setup
    original = prepared(cfg, store, svc)
    first = edit(svc, original, operation())
    assert first["job"]["result"]["provenance"]["method"] == "operator_mask_edit"
    assert first["job"]["result"]["logits_sha"] is None
    assert first["job"]["result"]["candidates"][0]["model_mask_quality_score"] is None
    assert first["job"]["result"]["candidates"][0]["bbox"] == [30, 25, 56, 46]
    second = edit(
        svc, first, operation("brush", "subtract", points=[[40, 30], [40, 40]])
    )
    restored = MaskEditingService(svc).apply(
        original["id"],
        "alice",
        second["revision"],
        original["image"]["id"],
        first["job"]["id"],
        0,
    )
    assert restored["job"]["request"]["undo"]["job_id"] == original["job"]["id"]
    assert (
        restored["job"]["result"]["candidates"] == first["job"]["result"]["candidates"]
    )
    approved = approve(svc, restored)
    view = approved["views"][0]
    assert [r["request"]["kind"] for r in view["mask_lineage"]] == [
        "restore",
        "operator_edit",
        "sam",
        "operator_edit",
    ]
    assert (
        view["mask_lineage"][2]["selected"]["mask_sha"]
        == original["job"]["result"]["candidates"][0]["mask_sha"]
    )
    obj = svc.commit(
        original["id"],
        "alice",
        approved["revision"],
        "operator object",
        "save-edited",
        True,
    )
    assert obj["name"] == "operator object"
    # Explicitly purging discarded records cannot remove saved lineage blobs.
    svc.purge_discarded("alice")
    for item in view["mask_lineage"]:
        for candidate in item["candidates"]:
            svc.blob(candidate["mask_sha"])
        if item["logits_sha"]:
            svc.blob(item["logits_sha"])


def test_edit_owner_revision_source_and_empty_mask_gates(setup):
    cfg, store, svc = setup
    draft = prepared(cfg, store, svc)
    with pytest.raises(AssistantError, match="own"):
        MaskEditingService(svc).apply(
            draft["id"],
            "bob",
            draft["revision"],
            draft["image"]["id"],
            draft["job"]["id"],
            0,
            operation(),
        )
    with pytest.raises(AssistantError, match="source changed"):
        MaskEditingService(svc).apply(
            draft["id"],
            "alice",
            draft["revision"],
            "wrong-source",
            draft["job"]["id"],
            0,
            operation(),
        )
    current = edit(svc, draft, operation())
    with pytest.raises(AssistantError, match="changed"):
        edit(svc, draft, operation())
    with pytest.raises(AssistantError, match="current completed"):
        MaskEditingService(svc).apply(
            draft["id"],
            "alice",
            current["revision"],
            draft["image"]["id"],
            draft["job"]["id"],
            0,
            operation(),
        )
    empty = edit(
        svc,
        current,
        operation(mode="subtract", points=[[0, 0], [95, 0], [95, 71], [0, 71]]),
    )
    with pytest.raises(AssistantError, match="empty"):
        approve(svc, empty)


def test_original_cv_wand_and_brush_are_explicit_and_bounded(setup):
    cfg, _, _ = setup
    rgb = np.full((72, 96, 3), 20, np.uint8)
    rgb[20:50, 25:65] = (60, 100, 150)
    empty = np.zeros((72, 96), np.uint8)
    wand = raster_edit(
        rgb,
        empty,
        operation("wand", "add", points=[[40, 30]], tolerance=0),
        cfg.enrollment,
    )
    assert np.count_nonzero(wand) == 1200
    brushed = raster_edit(
        rgb, wand, operation("brush", "subtract", points=[[40, 30]]), cfg.enrollment
    )
    assert brushed[30, 40] == 0
    assert np.count_nonzero(brushed) < 1200
    assert (rgb[30, 40] == [60, 100, 150]).all()
    for op in [
        operation(points=[[0, 0]] * 2049),
        operation(points=[[96, 0]]),
        operation("wand", "add", points=[[40, 30]], tolerance=256),
        operation("brush", "add", radius=129),
        operation("bogus"),
    ]:
        with pytest.raises(AssistantError):
            raster_edit(rgb, empty, op, cfg.enrollment)


def test_refinement_passes_exact_selected_original_logits_and_has_no_manual_fallback(
    setup,
):
    cfg, store, svc = setup
    draft = prepared(cfg, store, svc)
    result = draft["job"]["result"]
    logits = np.stack([np.full((256, 256), n, np.float32) for n in [1, 2, 3]])
    raw = io.BytesIO()
    np.savez_compressed(raw, logits=logits)
    with store.db:
        result["logits_sha"] = svc.put_blob(raw.getvalue(), "application/octet-stream")
        result["provenance"] = {
            "method": "original_sam21_tiny_image_predictor",
            "source_revision": SAM_REVISION,
            "checkpoint_sha256": SAM_WEIGHT_SHA,
        }
        result["candidates"] *= 3
        store.db.execute(
            "UPDATE enrollment_jobs SET result_json=? WHERE id=?",
            (json.dumps(result), draft["job"]["id"]),
        )
    parent = {"job_id": draft["job"]["id"], "candidate": 2}
    next_draft = svc.select(
        draft["id"],
        "alice",
        draft["revision"],
        draft["image"]["id"],
        [[40, 30]],
        [1],
        [20, 10, 70, 60],
        "refine",
        parent,
    )

    def infer(payload, prompt, key, prior):
        assert prior["payload"] == raw.getvalue()
        assert np.array_equal(
            load_prior(prior["payload"], prior["candidate"]), logits[2:3]
        )
        assert prompt["points"] == [[40, 30]]
        return fixture_infer(payload, prompt, key)

    EnrollmentRunner(cfg, infer).tick(store)
    current = svc.detail(next_draft["id"], "alice")
    assert current["job"]["result"]["request"]["parent"]["candidate"] == 2
    manual = edit(svc, current, operation())
    with pytest.raises(AssistantError, match="logits"):
        svc.select(
            manual["id"],
            "alice",
            manual["revision"],
            manual["image"]["id"],
            [[40, 30]],
            [1],
            None,
            "refine",
            {"job_id": manual["job"]["id"], "candidate": 0},
        )
    with pytest.raises(AssistantError, match="logits|pickle"):
        load_prior(b"not-original-logits", 0)


def test_edit_compare_and_publish_rejects_lifecycle_race(setup, monkeypatch):
    import teach_and_find.registration.mask_editing as module

    cfg, store, svc = setup
    draft = prepared(cfg, store, svc)
    original = module.raster_edit

    def paused(*args):
        svc.pause(draft["id"], "alice")
        return original(*args)

    monkeypatch.setattr(module, "raster_edit", paused)
    with pytest.raises(AssistantError):
        edit(svc, draft, operation())
    assert svc.detail(draft["id"], "alice")["job"]["id"] == draft["job"]["id"]


def test_edit_quota_and_deadline_do_not_publish(setup, monkeypatch):
    import teach_and_find.registration.mask_editing as module

    cfg, store, svc = setup
    draft = prepared(cfg, store, svc)
    svc.cfg = replace(cfg.enrollment, edit_timeout_s=0)
    with pytest.raises(AssistantError, match="time budget"):
        edit(svc, draft, operation())
    svc.cfg = replace(cfg.enrollment, max_revisions=1)
    with pytest.raises(AssistantError, match="history budget"):
        edit(svc, draft, operation())
    assert svc.detail(draft["id"], "alice")["revision"] == draft["revision"]


def test_real_api_edit_admission_is_bounded_and_stop_remains_independent(
    setup, monkeypatch
):
    import threading
    from concurrent.futures import ThreadPoolExecutor
    import time
    from fastapi.testclient import TestClient
    from teach_and_find.mobile.api import create_app
    from teach_and_find.registration.service import EnrollmentService
    from test_enrollment import sample
    import teach_and_find.registration.mask_editing as module

    cfg, store, _ = setup
    app = create_app(cfg)
    entered, release = threading.Event(), threading.Event()
    raster = module.raster_edit

    def blocked(*args):
        entered.set()
        assert release.wait(2)
        return raster(*args)

    monkeypatch.setattr(module, "raster_edit", blocked)
    with TestClient(app) as client, ThreadPoolExecutor(max_workers=1) as executor:
        client.post(
            "/api/session", json={"token": app.state.sessions.token}
        ).raise_for_status()
        client.post("/api/stop").raise_for_status()
        assert app.state.runtime.motion_stopped.wait(1)
        client.get("/api/enrollments").raise_for_status()
        owner = client.cookies.get("puppypi_registration_owner")
        invalid = client.post(
            "/api/enrollments/missing/restore",
            json={
                "revision": 0,
                "image_id": "missing",
                "parent": {"job_id": "missing", "candidate": 0},
            },
        )
        assert invalid.status_code != 201
        assert not app.state.runtime.enrollment_active.is_set()
        svc = EnrollmentService(store, cfg)
        d = svc.create(owner, "api-edit", "mock")
        d = svc.capture(
            d["id"],
            owner,
            d["revision"],
            sample(),
            {"mode": "mock", "captured_at": "2026-11-05T00:00:00Z"},
        )
        d = svc.select(
            d["id"], owner, d["revision"], d["image"]["id"], [], [], [20, 10, 70, 60]
        )
        EnrollmentRunner(cfg, fixture_infer).tick(store)
        d = svc.detail(d["id"], owner)
        request = {
            "revision": d["revision"],
            "image_id": d["image"]["id"],
            "parent": {"job_id": d["job"]["id"], "candidate": 0},
            "operation": operation(),
        }
        future = executor.submit(
            client.post, f"/api/enrollments/{d['id']}/edits", json=request
        )
        try:
            assert entered.wait(1)
            second = client.post(f"/api/enrollments/{d['id']}/edits", json=request)
            assert second.json()["error"]["code"] == "ENROLLMENT_EDIT_BUSY"
            start = time.monotonic()
            client.post("/api/stop").raise_for_status()
            assert time.monotonic() - start < 1
        finally:
            release.set()
        edited = future.result(timeout=3)
        edited.raise_for_status()
        current = edited.json()
        # Public API accepts only an explicit parent selector, not opaque stored metadata.
        parent = current["job"]["request"]["parent"]
        request = {
            "revision": current["revision"],
            "image_id": d["image"]["id"],
            "parent": parent,
        }
        assert (
            client.post(f"/api/enrollments/{d['id']}/restore", json=request).status_code
            == 422
        )
        request["parent"] = {
            "job_id": parent["job_id"],
            "candidate": parent["candidate"],
        }
        restored = client.post(f"/api/enrollments/{d['id']}/restore", json=request)
        restored.raise_for_status()
        assert restored.json()["job"]["request"]["kind"] == "restore"


def test_old_worker_cannot_silently_process_a_new_refinement_as_fresh(setup):
    from teach_and_find.registration.service import profile

    cfg, store, svc = setup
    d = prepared(cfg, store, svc)
    old = profile(cfg.enrollment)
    old.pop("worker_protocol")
    with store.db:
        store.db.execute(
            "UPDATE enrollment_worker SET profile_json=?", (json.dumps(old),)
        )
    assert not svc.worker()["alive"]
    with pytest.raises(AssistantError, match="unavailable"):
        svc.select(
            d["id"],
            "alice",
            d["revision"],
            d["image"]["id"],
            [[40, 30]],
            [1],
            None,
            "alternatives",
        )


def test_unknown_worker_recipe_fails_without_calling_a_substitute(setup):
    cfg, store, svc = setup
    d = prepared(cfg, store, svc)
    queued = svc.select(
        d["id"],
        "alice",
        d["revision"],
        d["image"]["id"],
        [[40, 30]],
        [1],
        None,
        "alternatives",
    )
    with store.db:
        store.db.execute(
            "UPDATE enrollment_jobs SET request_json=? WHERE id=?",
            (
                json.dumps({"version": 9, "kind": "sam", "mode": "alternatives"}),
                queued["job"]["id"],
            ),
        )

    def forbidden(*args):
        pytest.fail("Unknown requests cannot invoke inference")

    with pytest.raises(AssistantError, match="Unknown SAM"):
        EnrollmentRunner(cfg, forbidden).tick(store)
    assert svc.detail(d["id"], "alice")["job"]["status"] == "failed"
