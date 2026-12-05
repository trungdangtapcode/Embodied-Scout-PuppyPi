"""Operator reference uploads, object history and original image delivery."""

import io

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from PIL import Image
from starlette.concurrency import run_in_threadpool

from teach_and_find.mobile.requests import RenameRequest
from teach_and_find.model_sightings import recorded_sightings
from teach_and_find.storage import EvidenceStore


def library_router(cfg, robot, open_library, authorized, *, prefix="/api"):
    router = APIRouter(prefix=prefix, dependencies=[Depends(authorized)])

    @router.get("/objects")
    def objects(archived: bool = False):
        with open_library() as library:
            return library.list(include_archived=archived)

    @router.post("/objects")
    async def teach(
        name: str = Form(...),
        files: list[UploadFile] = File(...),
    ):
        if not 1 <= len(files) <= 8:
            raise HTTPException(422, "Choose one to eight reference crops.")
        images = []
        for upload in files:
            data = await upload.read(cfg.mobile.max_upload_bytes + 1)
            await upload.close()
            if len(data) > cfg.mobile.max_upload_bytes:
                raise HTTPException(413, "Image exceeds the upload limit.")
            try:
                with Image.open(io.BytesIO(data)) as header:
                    if header.format not in {"PNG", "JPEG"}:
                        raise ValueError("Unsupported image format.")
                    if header.width * header.height > cfg.mobile.max_image_pixels:
                        raise ValueError("Image dimensions exceed the limit.")
                    header.verify()
                image = cv2.imdecode(
                    np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR
                )
                if image is None:
                    raise ValueError("Unreadable image.")
            except (ValueError, OSError, Image.DecompressionBombError) as error:
                raise HTTPException(
                    422, "Use a valid, reasonably sized PNG or JPEG image."
                ) from error
            images.append(image)

        def enroll():
            with open_library() as library:
                return library.teach(name, images, lineage=[
                    {"source": "user_file_upload", "identity_source": "operator",
                     "view_grouping_source": "operator", "capture_time": None,
                     "descriptor_method": library.signature} for _ in images
                ])

        result = await run_in_threadpool(enroll)
        robot.event("object_taught", f"Enrolled {result['name']}.")
        return result

    @router.patch("/objects/{object_id}")
    def rename(object_id: str, body: RenameRequest):
        with open_library() as library:
            return library.rename(object_id, body.name)

    @router.delete("/objects/{object_id}")
    def archive(object_id: str):
        with open_library() as library:
            return library.archive(object_id)

    @router.get("/objects/{object_id}/history")
    def history(object_id: str):
        with open_library() as library:
            return {
                "observations": library.history(
                    object_id, limit=cfg.assistant.history_limit
                ),
                "last_seen": library.last_seen(object_id, mode=robot.device.mode),
                "automatic_sightings": recorded_sightings(
                    library.store, object_id, limit=cfg.assistant.history_limit
                ),
            }

    @router.get("/evidence/{digest}")
    def evidence(digest: str):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            return Response(store.image_bytes(digest), media_type="image/png")

    return router
