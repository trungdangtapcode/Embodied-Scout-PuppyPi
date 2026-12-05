"""Owned immutable reference drafts. Model selection never asserts physical identity."""

from dataclasses import asdict
import hashlib
import io
import json
from pathlib import Path
import time
from uuid import uuid4

import numpy as np
from PIL import Image, __version__ as pillow_version

from teach_and_find.errors import AssistantError
from teach_and_find.library import build_library, utc_now
from teach_and_find.storage import owner_key


def profile(cfg):
    return {
        "method": cfg.profile,
        "worker_protocol": 2,
        "source": str(Path(cfg.source).resolve()),
        "checkpoint": str(Path(cfg.checkpoint).resolve()),
        "device": cfg.device,
        "threads": cfg.threads,
        "cuda_budget_mib": cfg.cuda_budget_mib,
    }


def png(pixels):
    out = io.BytesIO()
    Image.fromarray(pixels).save(out, format="PNG")
    return out.getvalue()


def decode(payload):
    with Image.open(io.BytesIO(payload)) as image:
        return np.array(image.convert("RGB"))


class EnrollmentService:
    def __init__(self, store, settings, *, expected_worker_pid=None, expected_worker_profile=None):
        self.store, self.settings, self.cfg = store, settings, settings.enrollment
        self.db = store.db
        self.expected_worker_pid = expected_worker_pid
        self.worker_profile = expected_worker_profile or profile(self.cfg)

    def worker(self):
        row = self.db.execute("SELECT * FROM enrollment_worker WHERE id=1").fetchone()
        if row is None:
            return None
        return {
            "status": row["status"],
            "error": json.loads(row["error_json"]) if row["error_json"] else None,
            "alive": time.time() - row["seen_at"] < self.cfg.worker_stale_s
            and row["status"] == "ready"
            and (self.expected_worker_pid is None or row["pid"] == self.expected_worker_pid)
            and json.loads(row["profile_json"]) == self.worker_profile,
        }

    def require_worker(self):
        if not self.cfg.enabled:
            raise AssistantError(
                "ENROLLMENT_DISABLED", "Camera registration is disabled on this host."
            )
        if not (self.worker() or {}).get("alive"):
            raise AssistantError(
                "ENROLLMENT_WORKER_UNAVAILABLE",
                "SAM selection worker is unavailable. Start the registration worker; no substitute is used.",
            )

    def expire(self):
        with self.db:
            self.db.execute(
                "UPDATE enrollment_drafts SET status='expired',revision=revision+1 WHERE status IN ('editing','paused') AND expires_at<?",
                (time.time(),),
            )
            self.db.execute(
                "UPDATE enrollment_jobs SET status='cancelled' WHERE status IN ('pending','running') AND draft_id IN (SELECT id FROM enrollment_drafts WHERE status!='editing')"
            )

    def overview(self, owner):
        self.expire()
        return {
            "enabled": self.cfg.enabled,
            "worker": self.worker(),
            "method": self.cfg.profile,
            "discarded_count": self.db.execute(
                "SELECT COUNT(*) FROM enrollment_drafts WHERE owner=? AND status IN ('cancelled','expired')",
                (owner_key(owner),),
            ).fetchone()[0],
            "drafts": [
                dict(r)
                for r in self.db.execute(
                    "SELECT id,status FROM enrollment_drafts WHERE owner=? AND status IN ('editing','paused','saved') ORDER BY created_at DESC LIMIT ?",
                    (owner_key(owner), self.cfg.max_drafts),
                ).fetchall()
            ],
            "max_views": self.cfg.max_views,
        }

    def row(self, ident, owner=None, revision=None, *, editing=False):
        row = self.db.execute(
            "SELECT * FROM enrollment_drafts WHERE id=?", (ident,)
        ).fetchone()
        if row is None:
            raise AssistantError(
                "ENROLLMENT_NOT_FOUND", "Registration draft does not exist."
            )
        if owner is not None and row["owner"] != owner_key(owner):
            raise AssistantError(
                "ENROLLMENT_OWNERSHIP",
                "This device does not own the registration draft.",
            )
        if revision is not None and row["revision"] != revision:
            raise AssistantError(
                "ENROLLMENT_REVISION_CONFLICT",
                "Selection changed; refresh before saving.",
            )
        if editing and (row["status"] != "editing" or row["expires_at"] < time.time()):
            raise AssistantError(
                "ENROLLMENT_CLOSED", "Registration draft is closed or expired."
            )
        return row

    def detail(self, ident, owner):
        row = self.row(ident, owner)
        current = self.db.execute(
            "SELECT * FROM enrollment_jobs WHERE draft_id=? ORDER BY revision DESC LIMIT 1",
            (ident,),
        ).fetchone()
        image = self.db.execute(
            "SELECT id,record_json FROM enrollment_images WHERE draft_id=? ORDER BY rowid DESC LIMIT 1",
            (ident,),
        ).fetchone()
        return {
            "id": ident,
            "status": row["status"],
            "revision": row["revision"],
            "expires_at": row["expires_at"],
            "replacements": row["replacements"],
            "object_id": row["object_id"],
            "error": json.loads(row["error_json"]) if row["error_json"] else None,
            "image": {"id": image["id"], **json.loads(image["record_json"])}
            if image
            else None,
            "job": {
                "id": current["id"],
                "image_id": current["image_id"],
                "revision": current["revision"],
                "status": current["status"],
                "prompt": json.loads(current["prompt_json"]),
                "request": json.loads(current["request_json"]),
                "result": json.loads(current["result_json"])
                if current["result_json"]
                else None,
                "error": json.loads(current["error_json"])
                if current["error_json"]
                else None,
            }
            if current
            else None,
            "views": [
                json.loads(r[0])
                for r in self.db.execute(
                    "SELECT record_json FROM enrollment_views WHERE draft_id=? ORDER BY ordinal",
                    (ident,),
                )
            ],
        }

    def create(self, owner, key, mode):
        if not self.cfg.enabled:
            self.require_worker()
        self.expire()
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            existing = self.db.execute(
                "SELECT id,mode FROM enrollment_drafts WHERE owner=? AND request_key=?",
                (owner_key(owner), key),
            ).fetchone()
            if existing:
                if existing["mode"] != mode:
                    raise AssistantError(
                        "IDEMPOTENCY_CONFLICT",
                        "Registration key belongs to a different source mode.",
                    )
                return self.detail(existing["id"], owner)
            if self.db.execute(
                "SELECT 1 FROM enrollment_drafts WHERE status IN ('editing','paused')"
            ).fetchone():
                raise AssistantError(
                    "ENROLLMENT_BUSY",
                    "Another registration draft is open. Resume or cancel it first.",
                )
            if (
                self.db.execute("SELECT COUNT(*) FROM enrollment_drafts").fetchone()[0]
                >= self.cfg.max_drafts
            ):
                raise AssistantError(
                    "ENROLLMENT_CAPACITY",
                    "Registration history is full; remove a closed draft.",
                )
            ident = str(uuid4())
            self.db.execute(
                "INSERT INTO enrollment_drafts(id,owner,request_key,mode,profile_json,status,expires_at,created_at) VALUES(?,?,?,?,?,'editing',?,?)",
                (
                    ident,
                    owner_key(owner),
                    key,
                    mode,
                    json.dumps(self.worker_profile),
                    time.time() + self.cfg.idle_s,
                    utc_now(),
                ),
            )
        return self.detail(ident, owner)

    def blob(self, sha):
        row = self.db.execute(
            "SELECT media_type,payload FROM enrollment_blobs WHERE sha=?", (sha,)
        ).fetchone()
        if not row:
            raise AssistantError(
                "ENROLLMENT_BLOB_NOT_FOUND", "Registration evidence is missing."
            )
        if hashlib.sha256(row[1]).hexdigest() != sha:
            raise AssistantError(
                "ENROLLMENT_BLOB_CORRUPT",
                "Registration evidence failed its digest check.",
            )
        return row[1], row[0]

    def put_blob(self, payload, media_type):
        sha = hashlib.sha256(payload).hexdigest()
        existing = self.db.execute(
            "SELECT size FROM enrollment_blobs WHERE sha=?", (sha,)
        ).fetchone()
        used = self.db.execute(
            "SELECT COALESCE(SUM(size),0) FROM enrollment_blobs"
        ).fetchone()[0]
        if not existing and used + len(payload) > self.cfg.storage_bytes:
            raise AssistantError(
                "ENROLLMENT_QUOTA", "Registration evidence storage is full."
            )
        self.db.execute(
            "INSERT OR IGNORE INTO enrollment_blobs VALUES(?,?,?,?)",
            (sha, media_type, payload, len(payload)),
        )
        return sha

    def capture(self, ident, owner, revision, jpeg, source):
        rgb = decode(jpeg)
        if rgb.shape[0] * rgb.shape[1] > self.settings.mobile.max_image_pixels:
            raise AssistantError(
                "ENROLLMENT_IMAGE_INVALID", "Image exceeds the source pixel budget."
            )
        canonical = png(rgb)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.row(ident, owner, revision, editing=True)
            if source["mode"] != row["mode"]:
                raise AssistantError(
                    "ENROLLMENT_MODE_MISMATCH",
                    "Cannot mix source modes in one registration.",
                )
            count, used = self.db.execute(
                "SELECT COUNT(*),COALESCE(SUM(size),0) FROM enrollment_images WHERE draft_id=?",
                (ident,),
            ).fetchone()
            if (
                count >= self.cfg.max_images
                or self.draft_bytes(ident) + len(jpeg) + len(canonical)
                > self.cfg.evidence_bytes
            ):
                raise AssistantError(
                    "ENROLLMENT_CAPACITY", "Draft image or byte budget exhausted."
                )
            image_id = str(uuid4())
            record = {
                **source,
                "source_jpeg_sha": self.put_blob(jpeg, "image/jpeg"),
                "canonical_sha": self.put_blob(canonical, "image/png"),
                "rgb_pixel_sha": hashlib.sha256(rgb.tobytes()).hexdigest(),
                "decoder": f"Pillow {pillow_version}:JPEG.convert(RGB), EXIF orientation not applied",
                "width": rgb.shape[1],
                "height": rgb.shape[0],
                "pinned_at": utc_now(),
            }
            self.db.execute(
                "INSERT INTO enrollment_images VALUES(?,?,?,?)",
                (image_id, ident, json.dumps(record), len(jpeg) + len(canonical)),
            )
            self.db.execute(
                "UPDATE enrollment_jobs SET status='replaced' WHERE draft_id=? AND status='pending'",
                (ident,),
            )
            self.db.execute(
                "UPDATE enrollment_drafts SET revision=revision+1,error_json=NULL,expires_at=? WHERE id=?",
                (time.time() + self.cfg.idle_s, ident),
            )
        return self.detail(ident, owner)

    def select(self, ident, owner, revision, image_id, points, labels, box, method=None, parent=None):
        from teach_and_find.registration.mask_editing import selection_recipe
        self.require_worker()
        image = self.db.execute(
            "SELECT * FROM enrollment_images WHERE id=? AND draft_id=?",
            (image_id, ident),
        ).fetchone()
        if not image:
            raise AssistantError(
                "ENROLLMENT_IMAGE_NOT_FOUND", "Select a pinned registration image."
            )
        record = json.loads(image["record_json"])
        w, h = record["width"], record["height"]
        if (
            len(points) != len(labels)
            or len(points) > self.cfg.max_points
            or (not points and box is None)
        ):
            raise AssistantError(
                "PROMPT_INVALID", "Supply a box or foreground/background points."
            )
        if any(
            len(p) != 2 or not (0 <= p[0] < w and 0 <= p[1] < h) for p in points
        ) or any(v not in (0, 1) for v in labels):
            raise AssistantError(
                "PROMPT_INVALID", "Points must be inside the pinned image."
            )
        if box is not None and (
            len(box) != 4
            or not (0 <= box[0] < box[2] <= w and 0 <= box[1] < box[3] <= h)
        ):
            raise AssistantError(
                "PROMPT_INVALID",
                "The box must have positive area inside the pinned image.",
            )
        prompt = {"points": points, "labels": labels, "box": box}
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.row(ident, owner, revision, editing=True)
            recipe = selection_recipe(self, ident, image_id, method, parent)
            latest_image = self.db.execute(
                "SELECT id FROM enrollment_images WHERE draft_id=? ORDER BY rowid DESC LIMIT 1",
                (ident,),
            ).fetchone()[0]
            if latest_image != image_id:
                raise AssistantError(
                    "ENROLLMENT_REVISION_CONFLICT",
                    "An older pinned image cannot replace the current selection.",
                )
            if (
                self.db.execute(
                    "SELECT COUNT(*) FROM enrollment_jobs WHERE draft_id=?", (ident,)
                ).fetchone()[0]
                >= self.cfg.max_revisions
            ):
                raise AssistantError(
                    "ENROLLMENT_CAPACITY",
                    "Prompt history budget exhausted; start a new draft.",
                )
            changed = self.db.execute(
                "UPDATE enrollment_jobs SET status='replaced' WHERE draft_id=? AND status='pending'",
                (ident,),
            ).rowcount
            self.db.execute(
                "UPDATE enrollment_drafts SET revision=revision+1,replacements=replacements+?,error_json=NULL,expires_at=? WHERE id=?",
                (changed, time.time() + self.cfg.idle_s, ident),
            )
            self.db.execute(
                "INSERT INTO enrollment_jobs(id,draft_id,image_id,revision,status,prompt_json,created_at,profile_json,request_json) VALUES(?,?,?,?,'pending',?,?,?,?)",
                (
                    str(uuid4()),
                    ident,
                    image_id,
                    revision + 1,
                    json.dumps(prompt),
                    time.time(),
                    json.dumps(self.worker_profile),
                    json.dumps(recipe),
                ),
            )
        return self.detail(ident, owner)

    def approve(self, ident, owner, revision, job_id, candidate):
        from teach_and_find.registration.mask_editing import lineage
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.row(ident, owner, revision, editing=True)
            job = self.db.execute(
                "SELECT * FROM enrollment_jobs WHERE id=? AND draft_id=? AND revision=? AND status='ready'",
                (job_id, ident, revision),
            ).fetchone()
            if not job:
                raise AssistantError(
                    "ENROLLMENT_REVISION_CONFLICT",
                    "Approve the current completed mask, not a previous selection.",
                )
            result = json.loads(job["result_json"])
            if not 0 <= candidate < len(result["candidates"]):
                raise AssistantError(
                    "ENROLLMENT_MASK_INVALID", "Choose an actual SAM mask candidate."
                )
            selected = result["candidates"][candidate]
            if not selected["foreground_pixels"]:
                raise AssistantError(
                    "ENROLLMENT_MASK_EMPTY",
                    "The selected mask is empty; refine the selection.",
                )
            view_count = self.db.execute(
                "SELECT COUNT(*) FROM enrollment_views WHERE draft_id=?", (ident,)
            ).fetchone()[0]
            if view_count >= self.cfg.max_views:
                raise AssistantError(
                    "ENROLLMENT_CAPACITY",
                    "At most eight reference views are supported.",
                )
            image = self.db.execute(
                "SELECT record_json FROM enrollment_images WHERE id=?",
                (job["image_id"],),
            ).fetchone()
            source = json.loads(image[0])
            rgb = decode(self.blob(source["canonical_sha"])[0])
            x1, y1, x2, y2 = selected["bbox"]
            crop = png(rgb[y1:y2, x1:x2])
            if self.draft_bytes(ident) + len(crop) > self.cfg.evidence_bytes:
                raise AssistantError(
                    "ENROLLMENT_QUOTA", "Draft crop evidence budget exhausted."
                )
            crop_sha = self.put_blob(crop, "image/png")
            view = {
                "ordinal": view_count,
                "image_id": job["image_id"],
                "source": source,
                "prompt": json.loads(job["prompt_json"]),
                "prompt_revision": job["revision"],
                "mask_sha": selected["mask_sha"],
                "crop_sha": crop_sha,
                "bbox": selected["bbox"],
                "raw_mask_scores": [
                    c["model_mask_quality_score"] for c in result["candidates"]
                ],
                "candidate": candidate,
                "inference": result["provenance"],
                "logits_sha": result["logits_sha"],
                "mask_lineage": lineage(self, job_id, candidate),
                "mask_method": result["provenance"]["method"],
                "approved_by": owner_key(owner),
                "approved_at": utc_now(),
                "identity_source": "operator",
                "view_grouping_source": "operator",
                "angle_deg": None,
                "evidence_bytes": len(crop),
            }
            self.db.execute(
                "INSERT INTO enrollment_views VALUES(?,?,?,?,?)",
                (ident, view_count, job_id, candidate, json.dumps(view)),
            )
            self.db.execute(
                "UPDATE enrollment_drafts SET revision=revision+1,expires_at=? WHERE id=?",
                (time.time() + self.cfg.idle_s, ident),
            )
        return self.detail(ident, owner)

    def commit(
        self,
        ident,
        owner,
        revision,
        name,
        key,
        same_object,
        object_id=None,
        gallery_revision=None,
    ):
        request = {
            "name": name,
            "key": key,
            "same_object": same_object,
            "object_id": object_id,
            "gallery_revision": gallery_revision,
        }
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.row(ident, owner)
            if row["status"] == "saved":
                if json.loads(row["commit_json"]) != request:
                    raise AssistantError(
                        "IDEMPOTENCY_CONFLICT",
                        "Saved registration cannot be committed with different data.",
                    )
                return build_library(self.store, self.settings).get(row["object_id"])
            self.row(ident, owner, revision, editing=True)
            if not same_object:
                raise AssistantError(
                    "ENROLLMENT_CONFIRMATION_REQUIRED",
                    "Confirm that the approved views show the same intended object.",
                )
            views = [
                json.loads(r[0])
                for r in self.db.execute(
                    "SELECT record_json FROM enrollment_views WHERE draft_id=? ORDER BY ordinal",
                    (ident,),
                )
            ]
            if not views:
                raise AssistantError(
                    "REFERENCES_REQUIRED",
                    "Approve at least one actual SAM-selected reference view.",
                )
            library = build_library(self.store, self.settings)
            if object_id is not None and gallery_revision is None:
                raise AssistantError(
                    "GALLERY_REVISION_CONFLICT",
                    "Appending requires the expected gallery revision.",
                )
            for view in views:
                view["registration_id"] = ident
                view["descriptor_method"] = library.signature
            images = [
                decode(self.blob(v["crop_sha"])[0])[:, :, ::-1].copy() for v in views
            ]
            obj = library.teach(
                name,
                images,
                object_id=object_id,
                append=object_id is not None,
                expected_revision=gallery_revision,
                lineage=views,
            )
            self.db.execute(
                "UPDATE enrollment_drafts SET status='saved',object_id=?,commit_json=?,revision=revision+1 WHERE id=?",
                (obj["id"], json.dumps(request), ident),
            )
            self.db.execute(
                "UPDATE enrollment_jobs SET status='cancelled' WHERE draft_id=? AND status IN ('pending','running')",
                (ident,),
            )
        return obj

    def cancel(self, ident, owner):
        with self.db:
            row = self.row(ident, owner)
            if row["status"] == "saved":
                raise AssistantError(
                    "ENROLLMENT_CLOSED", "A saved registration cannot be cancelled."
                )
            self.db.execute(
                "UPDATE enrollment_drafts SET status='cancelled',revision=revision+1 WHERE id=?",
                (ident,),
            )
            self.db.execute(
                "UPDATE enrollment_jobs SET status='cancelled' WHERE draft_id=? AND status IN ('pending','running')",
                (ident,),
            )
        return self.detail(ident, owner)

    def draft_bytes(self, ident):
        total = self.db.execute(
            "SELECT COALESCE(SUM(size),0) FROM enrollment_images WHERE draft_id=?",
            (ident,),
        ).fetchone()[0]
        for row in self.db.execute(
            "SELECT result_json FROM enrollment_jobs WHERE draft_id=? AND result_json IS NOT NULL",
            (ident,),
        ):
            total += json.loads(row[0]).get("evidence_bytes", 0)
        for row in self.db.execute(
            "SELECT record_json FROM enrollment_views WHERE draft_id=?", (ident,)
        ):
            total += json.loads(row[0]).get("evidence_bytes", 0)
        return total

    def pause(self, ident, owner):
        with self.db:
            self.row(ident, owner, editing=True)
            self.db.execute(
                "UPDATE enrollment_drafts SET status='paused',revision=revision+1 WHERE id=?",
                (ident,),
            )
            self.db.execute(
                "UPDATE enrollment_jobs SET status='cancelled' WHERE draft_id=? AND status IN ('pending','running')",
                (ident,),
            )
        return self.detail(ident, owner)

    def reset(self, ident, owner, revision):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.row(ident, owner, revision, editing=True)
            self.db.execute(
                "UPDATE enrollment_drafts SET revision=revision+1 WHERE id=?", (ident,)
            )
            self.db.execute(
                "UPDATE enrollment_jobs SET status='cancelled' WHERE draft_id=? AND status IN ('pending','running')",
                (ident,),
            )
        return self.detail(ident, owner)

    def remove_view(self, ident, owner, revision, ordinal):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.row(ident, owner, revision, editing=True)
            rows = self.db.execute(
                "SELECT * FROM enrollment_views WHERE draft_id=? ORDER BY ordinal",
                (ident,),
            ).fetchall()
            if not 0 <= ordinal < len(rows):
                raise AssistantError(
                    "ENROLLMENT_VIEW_NOT_FOUND", "Reference view does not exist."
                )
            self.db.execute("DELETE FROM enrollment_views WHERE draft_id=?", (ident,))
            for index, row in enumerate(r for r in rows if r["ordinal"] != ordinal):
                record = json.loads(row["record_json"])
                record["ordinal"] = index
                self.db.execute(
                    "INSERT INTO enrollment_views VALUES(?,?,?,?,?)",
                    (ident, index, row["job_id"], row["candidate"], json.dumps(record)),
                )
            self.db.execute(
                "UPDATE enrollment_drafts SET revision=revision+1 WHERE id=?", (ident,)
            )
        return self.detail(ident, owner)

    def resume(self, ident, owner):
        with self.db:
            row = self.row(ident, owner)
            if (
                row["status"] not in {"editing", "paused"}
                or row["expires_at"] < time.time()
            ):
                raise AssistantError(
                    "ENROLLMENT_CLOSED",
                    "Draft expired or closed; start a new registration.",
                )
            self.db.execute(
                "UPDATE enrollment_drafts SET status='editing',expires_at=? WHERE id=?",
                (time.time() + self.cfg.idle_s, ident),
            )
        return self.detail(ident, owner)

    def purge_discarded(self, owner):
        """Explicit owner cleanup; retained reference lineage owns its evidence."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            ids = [
                r[0]
                for r in self.db.execute(
                    "SELECT id FROM enrollment_drafts WHERE owner=? AND status IN ('cancelled','expired')",
                    (owner_key(owner),),
                )
            ]
            for ident in ids:
                for table in [
                    "enrollment_views",
                    "enrollment_jobs",
                    "enrollment_images",
                ]:
                    self.db.execute(f"DELETE FROM {table} WHERE draft_id=?", (ident,))
                self.db.execute("DELETE FROM enrollment_drafts WHERE id=?", (ident,))
            used = set()

            def retain(value):
                if isinstance(value, dict):
                    for item in value.values():
                        retain(item)
                elif isinstance(value, list):
                    for item in value:
                        retain(item)
                elif isinstance(value, str) and len(value) == 64:
                    used.add(value)

            for table, column in [
                ("reference_lineage", "record_json"),
                ("enrollment_images", "record_json"),
                ("enrollment_jobs", "result_json"),
                ("enrollment_views", "record_json"),
            ]:
                for record in self.db.execute(
                    f"SELECT {column} FROM {table} WHERE {column} IS NOT NULL"
                ):
                    retain(json.loads(record[0]))
            for blob in self.db.execute("SELECT sha FROM enrollment_blobs").fetchall():
                if blob[0] not in used:
                    self.db.execute(
                        "DELETE FROM enrollment_blobs WHERE sha=?", (blob[0],)
                    )
        return {"removed_drafts": len(ids)}
