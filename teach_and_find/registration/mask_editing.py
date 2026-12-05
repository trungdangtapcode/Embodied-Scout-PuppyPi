"""Versioned mask recipes and original OpenCV operator editing; no learned substitute."""

import io
import json
import time
from uuid import uuid4

import cv2
import numpy as np
from PIL import Image

from teach_and_find.registration.service import decode, png
from teach_and_find.errors import AssistantError
from teach_and_find.library import utc_now
from teach_and_find.perception.sam_image import SAM_REVISION, SAM_WEIGHT_SHA
from teach_and_find.storage import owner_key


def completed(svc, ident, image_id, job_id, candidate):
    row = svc.db.execute(
        "SELECT * FROM enrollment_jobs WHERE id=? AND draft_id=? AND image_id=? AND status='ready'",
        (job_id, ident, image_id),
    ).fetchone()
    if row is None:
        raise AssistantError(
            "ENROLLMENT_PARENT_INVALID",
            "Choose a completed mask on this draft and image.",
        )
    result = json.loads(row["result_json"])
    image = svc.db.execute(
        "SELECT record_json FROM enrollment_images WHERE id=?", (image_id,)
    ).fetchone()
    if (
        image is None
        or result["source_image_sha"] != json.loads(image[0])["canonical_sha"]
    ):
        raise AssistantError(
            "ENROLLMENT_PARENT_INVALID",
            "Parent result does not match the canonical source.",
        )
    if not 0 <= candidate < len(result["candidates"]):
        raise AssistantError(
            "ENROLLMENT_PARENT_INVALID", "The parent candidate does not exist."
        )
    return row, result


def parent_record(row, result, candidate):
    return {
        "job_id": row["id"],
        "candidate": candidate,
        "mask_sha": result["candidates"][candidate]["mask_sha"],
        "source_image_sha": result["source_image_sha"],
        "logits_sha": result.get("logits_sha"),
    }


def selection_recipe(svc, ident, image_id, method, parent):
    if method is None and parent is None:
        return {"version": 1, "kind": "sam", "mode": "fresh"}
    if method not in {"alternatives", "refine"}:
        raise AssistantError(
            "ENROLLMENT_METHOD_INVALID",
            "Choose alternatives or explicit parent refinement.",
        )
    recipe = {"version": 2, "kind": "sam", "mode": method}
    if method == "alternatives":
        if parent is not None:
            raise AssistantError(
                "ENROLLMENT_PARENT_INVALID", "Alternatives must not carry a prior mask."
            )
        return recipe
    if parent is None:
        raise AssistantError(
            "ENROLLMENT_PARENT_INVALID",
            "Refinement requires an explicit selected parent.",
        )
    row, result = completed(svc, ident, image_id, parent["job_id"], parent["candidate"])
    provenance = result["provenance"]
    stored_profile = json.loads(row["profile_json"])
    current_profile = dict(svc.worker_profile)
    stored_protocol = stored_profile.pop("worker_protocol", None)
    current_profile.pop("worker_protocol")
    if (
        provenance.get("method") != "original_sam21_tiny_image_predictor"
        or provenance.get("source_revision") != SAM_REVISION
        or provenance.get("checkpoint_sha256") != SAM_WEIGHT_SHA
        or stored_profile != current_profile
        or stored_protocol not in (None, 2)
        or not result.get("logits_sha")
    ):
        raise AssistantError(
            "ENROLLMENT_LOGITS_INVALID",
            "This mask has no compatible original SAM logits; start explicit alternatives.",
        )
    # Verify immutable bytes at admission; decoding is confined to the model process.
    svc.blob(result["logits_sha"])
    recipe["parent"] = parent_record(row, result, parent["candidate"])
    return recipe


def load_prior(payload, candidate):
    """Called in the model process only, matching the author's image example."""
    try:
        with np.load(io.BytesIO(payload), allow_pickle=False) as archive:
            logits = archive["logits"]
        if (
            logits.dtype != np.float32
            or logits.ndim != 3
            or logits.shape[1:] != (256, 256)
            or logits.shape[0] not in (1, 3)
            or not 0 <= candidate < len(logits)
            or not np.isfinite(logits).all()
        ):
            raise ValueError("Invalid original low-resolution logits.")
        return logits[candidate][None, :, :].copy()
    except (ValueError, KeyError, OSError) as error:
        raise AssistantError("ENROLLMENT_LOGITS_INVALID", str(error)) from error


def raster_edit(rgb, base, operation, cfg):
    """Apply explicit source-pixel geometry through the original OpenCV API."""
    if base.shape != rgb.shape[:2] or not np.isin(base, [0, 255]).all():
        raise AssistantError(
            "ENROLLMENT_MASK_INVALID", "Parent mask is not a binary source-sized mask."
        )
    kind, mode = operation["tool"], operation["mode"]
    points = operation["points"]
    h, w = base.shape
    if (
        not 1 <= len(points) <= cfg.max_edit_vertices
        or any(len(p) != 2 or not (0 <= p[0] < w and 0 <= p[1] < h) for p in points)
        or mode not in {"add", "subtract", "replace"}
        or (mode == "replace" and kind != "lasso")
    ):
        raise AssistantError(
            "ENROLLMENT_EDIT_INVALID", "Invalid source-pixel geometry or edit mode."
        )
    vertices = np.rint(points).astype(np.int32)
    vertices[:, 0] = np.clip(vertices[:, 0], 0, w - 1)
    vertices[:, 1] = np.clip(vertices[:, 1], 0, h - 1)
    region = np.zeros((h, w), np.uint8)
    if kind == "lasso":
        if len(points) < 3 or cv2.contourArea(vertices) < 1:
            raise AssistantError(
                "ENROLLMENT_EDIT_INVALID", "A lasso needs at least three points."
            )
        cv2.fillPoly(region, [vertices], 255, lineType=cv2.LINE_8)
    elif kind == "brush":
        radius = operation["radius"]
        if not 1 <= radius <= cfg.max_brush_radius:
            raise AssistantError(
                "ENROLLMENT_EDIT_INVALID",
                "Brush radius exceeds the source-pixel budget.",
            )
        for a, b in zip(vertices[:-1], vertices[1:]):
            cv2.line(region, tuple(a), tuple(b), 255, 2 * radius, cv2.LINE_8)
        for p in (vertices[0], vertices[-1]):
            cv2.circle(region, tuple(p), radius, 255, -1, cv2.LINE_8)
    elif kind == "wand":
        tolerance = operation["tolerance"]
        if len(points) != 1 or not 0 <= tolerance <= 255:
            raise AssistantError(
                "ENROLLMENT_EDIT_INVALID",
                "Color Wand requires one seed and RGB tolerance 0–255.",
            )
        padded = np.zeros((h + 2, w + 2), np.uint8)
        cv2.floodFill(
            rgb.copy(),
            padded,
            tuple(vertices[0]),
            (0, 0, 0),
            (tolerance,) * 3,
            (tolerance,) * 3,
            4 | cv2.FLOODFILL_FIXED_RANGE | cv2.FLOODFILL_MASK_ONLY | (255 << 8),
        )
        region = padded[1:-1, 1:-1].copy()
    else:
        raise AssistantError(
            "ENROLLMENT_EDIT_INVALID", "Unknown edit tool; no substitute."
        )
    if mode == "replace":
        return region
    if mode == "add":
        return cv2.bitwise_or(base, region)
    return cv2.bitwise_and(base, cv2.bitwise_not(region))


class MaskEditingService:
    """Compute outside transactions, then compare-and-publish an immutable result."""

    def __init__(self, svc):
        self.svc, self.db = svc, svc.db

    def apply(
        self, ident, owner, revision, image_id, job_id, candidate, operation=None
    ):
        svc = self.svc
        if not svc.cfg.enabled:
            raise AssistantError(
                "ENROLLMENT_DISABLED", "Mask editing is disabled on this host."
            )
        svc.row(ident, owner, revision, editing=True)
        latest = svc.detail(ident, owner)
        if not latest["image"] or latest["image"]["id"] != image_id:
            raise AssistantError(
                "ENROLLMENT_REVISION_CONFLICT", "The frozen source changed."
            )
        row, result = completed(svc, ident, image_id, job_id, candidate)
        parent = parent_record(row, result, candidate)
        if operation is not None and (row["revision"] != revision):
            raise AssistantError(
                "ENROLLMENT_REVISION_CONFLICT", "Edit only the current completed mask."
            )
        start = time.perf_counter()
        if operation is None:
            # Undo restores a recorded result, including its original raw candidate order.
            output = {**result, "evidence_bytes": 0}
            previous = json.loads(row["request_json"])
            recipe = {
                "version": 2,
                "kind": "restore",
                "parent": parent,
                "preferred_candidate": candidate,
                "undo": previous.get("undo", previous.get("parent")),
            }
            payload = None
            if latest["job"] and latest["job"]["status"] == "ready":
                recipe["replaced_job_id"] = latest["job"]["id"]
        else:
            output, payload = self.edited_result(latest["image"], parent, operation)
            recipe = {
                "version": 2,
                "kind": "operator_edit",
                "parent": parent,
                "operation": operation,
            }
        if time.perf_counter() - start > svc.cfg.edit_timeout_s:
            raise AssistantError(
                "ENROLLMENT_EDIT_TIMEOUT",
                "Edit exceeded its time budget; no result was published.",
            )
        recipe.update(actor=owner_key(owner), created_at=utc_now())
        return self.publish(
            ident, owner, revision, image_id, row, output, recipe, payload
        )

    def edited_result(self, source, parent, operation):
        svc = self.svc
        start = time.perf_counter()
        rgb = decode(svc.blob(source["canonical_sha"])[0])
        with Image.open(io.BytesIO(svc.blob(parent["mask_sha"])[0])) as mask:
            base = np.array(mask.convert("L"))
        edited = raster_edit(rgb, base, operation, svc.cfg)
        payload = png(edited)
        ys, xs = np.nonzero(edited)
        entry_points = {
            "lasso": ["cv2.fillPoly"],
            "brush": ["cv2.line", "cv2.circle"],
            "wand": ["cv2.floodFill"],
        }
        output = {
            "source_image_sha": source["canonical_sha"],
            "logits_sha": None,
            "evidence_bytes": len(payload),
            "candidates": [
                {
                    "model_mask_quality_score": None,
                    "foreground_pixels": int(len(xs)),
                    "bbox": [
                        int(xs.min()),
                        int(ys.min()),
                        int(xs.max()) + 1,
                        int(ys.max()) + 1,
                    ]
                    if len(xs)
                    else None,
                }
            ],
            "metrics": {"total_s": time.perf_counter() - start},
            "provenance": {
                "method": "operator_mask_edit",
                "framework": "OpenCV",
                "opencv_version": cv2.__version__,
                "entry_points": entry_points[operation["tool"]],
                "tool": operation["tool"],
                "identity_source": "operator",
                "model_quality_score": None,
            },
        }
        return output, payload

    def publish(self, ident, owner, revision, image_id, row, output, recipe, payload):
        svc = self.svc
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            svc.row(ident, owner, revision, editing=True)
            if (
                self.db.execute(
                    "SELECT COUNT(*) FROM enrollment_jobs WHERE draft_id=?", (ident,)
                ).fetchone()[0]
                >= svc.cfg.max_revisions
            ):
                raise AssistantError(
                    "ENROLLMENT_CAPACITY", "Mask history budget exhausted."
                )
            if (
                svc.draft_bytes(ident) + output["evidence_bytes"]
                > svc.cfg.evidence_bytes
            ):
                raise AssistantError(
                    "ENROLLMENT_QUOTA", "Draft editing evidence budget exhausted."
                )
            if payload is not None:
                output["candidates"][0]["mask_sha"] = svc.put_blob(payload, "image/png")
            self.db.execute(
                "UPDATE enrollment_jobs SET status='replaced' WHERE draft_id=? AND status='pending'",
                (ident,),
            )
            self.db.execute(
                "UPDATE enrollment_drafts SET revision=revision+1,expires_at=? WHERE id=?",
                (time.time() + svc.cfg.idle_s, ident),
            )
            self.db.execute(
                "INSERT INTO enrollment_jobs(id,draft_id,image_id,revision,status,prompt_json,created_at,result_json,profile_json,request_json) VALUES(?,?,?,?,'ready',?,?,?,?,?)",
                (
                    str(uuid4()),
                    ident,
                    image_id,
                    revision + 1,
                    row["prompt_json"],
                    time.time(),
                    json.dumps(output),
                    json.dumps(svc.worker_profile),
                    json.dumps(recipe),
                ),
            )
        return svc.detail(ident, owner)


def lineage(svc, job_id, candidate):
    """Retain active ancestry and undone branches without inventing a selection."""
    records, seen = [], set()
    pending = [(job_id, candidate, "active")]
    while pending:
        job_id, candidate, role = pending.pop()
        if job_id in seen:
            continue  # Shared ancestors in the immutable edit DAG.
        if len(records) >= svc.cfg.max_revisions:
            raise AssistantError(
                "ENROLLMENT_LINEAGE_INVALID", "Mask history exceeds its bound."
            )
        seen.add(job_id)
        row = svc.db.execute(
            "SELECT * FROM enrollment_jobs WHERE id=? AND status='ready'", (job_id,)
        ).fetchone()
        if row is None:
            raise AssistantError(
                "ENROLLMENT_LINEAGE_INVALID", "Required mask history is missing."
            )
        result = json.loads(row["result_json"])
        request = json.loads(row["request_json"])
        records.append(
            {
                "job_id": job_id,
                "candidate": candidate,
                "role": role,
                "request": request,
                "profile": json.loads(row["profile_json"]),
                "prompt": json.loads(row["prompt_json"]),
                "source_image_sha": result["source_image_sha"],
                "selected": result["candidates"][candidate]
                if candidate is not None
                else None,
                "candidates": result["candidates"],
                "logits_sha": result.get("logits_sha"),
                "provenance": result["provenance"],
            }
        )
        if request.get("replaced_job_id"):
            pending.append((request["replaced_job_id"], None, "undone_history"))
        parent = request.get("parent")
        if parent:
            if parent["job_id"] == job_id:
                raise AssistantError(
                    "ENROLLMENT_LINEAGE_INVALID",
                    "Mask history contains a self reference.",
                )
            pending.append((parent["job_id"], parent["candidate"], role))
    return records
