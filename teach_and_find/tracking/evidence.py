"""Content-addressed RGB and binary mask evidence for target tracking."""

from datetime import datetime
import hashlib
import io
import time
from uuid import uuid4

import numpy as np
from PIL import Image

from teach_and_find.camera import camera_identity
from teach_and_find.storage import AssistantError


def frame_record(store, frame):
    persisted_started = time.time() * 1000
    provenance = dict(frame.provenance)
    if not all(camera_identity(provenance)) or not frame.freshness_verified:
        raise AssistantError(
            "TRACKING_CAMERA_INVALID", "An identified timestamped camera is required."
        )
    return {
        "frame_id": frame.frame_id,
        "image_sha": store.save_image(frame.image),
        "captured_at": frame.captured_at,
        "capture_unix_ms": datetime.fromisoformat(frame.captured_at).timestamp() * 1000,
        "persistence_started_unix_ms": persisted_started,
        "width": int(frame.image.shape[1]),
        "height": int(frame.image.shape[0]),
        "provenance": provenance,
    }


def save_mask(store, mask):
    if mask.dtype != np.uint8 or mask.ndim != 2 or mask.max(initial=0) > 1:
        raise AssistantError(
            "TRACKING_MASK_INVALID", "Expected a binary HW uint8 model mask."
        )
    output = io.BytesIO()
    Image.fromarray(mask * 255).save(output, format="PNG")
    payload = output.getvalue()
    digest = hashlib.sha256(payload).hexdigest()
    directory = store.root / "tracking-masks"
    directory.mkdir(exist_ok=True)
    path = directory / f"{digest}.png"
    if not path.exists():
        temporary = directory / f"{digest}.{uuid4().hex}.tmp"
        temporary.write_bytes(payload)
        temporary.replace(path)
    return digest


def mask_bytes(store, digest):
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise AssistantError("TRACKING_MASK_INVALID", "Invalid mask digest.")
    path = store.root / "tracking-masks" / f"{digest}.png"
    if not path.exists():
        raise AssistantError("TRACKING_MASK_NOT_FOUND", "Saved model mask is missing.")
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != digest:
        raise AssistantError(
            "TRACKING_MASK_CORRUPT", "Saved model mask digest mismatch."
        )
    return payload
