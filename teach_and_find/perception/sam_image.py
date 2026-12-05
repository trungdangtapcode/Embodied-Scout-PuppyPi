"""Original pinned SAM 2.1 image predictor; no inference implementation is rewritten."""

import hashlib
import inspect
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

from teach_and_find.errors import AssistantError

SAM_REVISION = "2b90b9f5ceec907a1c18123530e92e794ad901a4"
SAM_WEIGHT_SHA = "7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69"
SAM_CONFIG = "configs/sam2.1/sam2.1_hiera_t.yaml"


def verify_sam(source, checkpoint):
    source, checkpoint = Path(source).resolve(), Path(checkpoint).resolve()
    if not (source / ".git").exists():
        raise AssistantError(
            "SAM_SOURCE_MISSING", "The required original SAM source is missing."
        )
    revision = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
    ).strip()
    if (
        revision != SAM_REVISION
        or subprocess.run(
            ["git", "-C", str(source), "diff", "--quiet", "HEAD"]
        ).returncode
    ):
        raise AssistantError(
            "SAM_SOURCE_MISMATCH", "The pinned original SAM source has changed."
        )
    if not checkpoint.is_file():
        raise AssistantError(
            "SAM_CHECKPOINT_MISSING", "The required SAM 2.1 tiny checkpoint is missing."
        )
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest() != SAM_WEIGHT_SHA:
        raise AssistantError(
            "SAM_CHECKPOINT_MISMATCH", "SAM checkpoint failed its digest check."
        )
    return {
        "source_revision": revision,
        "checkpoint_sha256": SAM_WEIGHT_SHA,
        "config": SAM_CONFIG,
        "config_sha256": hashlib.sha256(
            (source / "sam2" / SAM_CONFIG).read_bytes()
        ).hexdigest(),
        "method": "original_sam21_tiny_image_predictor",
        "precision": "float32",
        "postprocessing": "dynamic_multimask_disabled;holes=0;sprinkles=0",
    }


class SamImageModel:
    """One verified model and one upstream image-feature cache, owned by a worker."""

    def __init__(
        self,
        source,
        checkpoint,
        device="cpu",
        threads=4,
        cuda_budget_mib=768,
        *,
        configure_torch=True,
    ):
        self.provenance = verify_sam(source, checkpoint)
        if device.split(":")[0] == "cpu":
            os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
        import torch

        self.torch = torch
        self.device = torch.device(device)
        if self.device.type not in {"cpu", "cuda"}:
            raise AssistantError(
                "SAM_DEVICE_INVALID", "Unsupported SAM device; no substitute."
            )
        if configure_torch:
            torch.set_num_threads(threads)
            torch.set_num_interop_threads(1)
            torch.manual_seed(0)
        if self.device.type == "cuda":
            if not torch.cuda.is_available():
                raise AssistantError(
                    "SAM_CUDA_UNAVAILABLE",
                    "Requested CUDA is unavailable; no CPU retry.",
                )
            torch.cuda.set_device(self.device)
            torch.cuda.set_per_process_memory_fraction(
                cuda_budget_mib
                * 1024**2
                / torch.cuda.get_device_properties(self.device).total_memory,
                self.device,
            )
        sys.path.insert(0, str(Path(source).resolve()))
        from sam2.build_sam import build_sam2
        from sam2.sam2_image_predictor import SAM2ImagePredictor

        executed = Path(inspect.getfile(SAM2ImagePredictor)).resolve()
        if executed != Path(source).resolve() / "sam2/sam2_image_predictor.py":
            raise AssistantError(
                "SAM_IMPORT_MISMATCH",
                "Python imported SAM from another checkout; no source substitution.",
            )
        self.provenance.update(
            entrypoint_file=str(executed),
            entrypoint_sha256=hashlib.sha256(executed.read_bytes()).hexdigest(),
        )

        self.predictor = SAM2ImagePredictor(
            build_sam2(
                SAM_CONFIG,
                str(Path(checkpoint).resolve()),
                device=str(self.device),
                apply_postprocessing=False,
            ),
            max_hole_area=0,
            max_sprinkle_area=0,
        )
        self.key = None
        self.provenance.update(
            device=str(self.device),
            torch_version=str(torch.__version__),
            torch_threads=threads,
        )

    def sync(self):
        if self.device.type == "cuda":
            self.torch.cuda.synchronize(self.device)

    def clear(self):
        self.predictor.reset_predictor()
        self.key = None

    def select(self, image_bgr, prompt, cache_key=None, *, mask_input=None):
        # The caller key binds owner/image/decoder/config; the pixel digest also
        # prevents a caller mistake from reusing features for another image.
        rgb = image_bgr[:, :, ::-1].copy()
        key = (cache_key, hashlib.sha256(rgb.tobytes()).hexdigest(), tuple(rgb.shape))
        start = time.perf_counter()
        cached = cache_key is not None and self.key == key
        with self.torch.inference_mode():
            if not cached:
                self.predictor.set_image(rgb)
                self.key = key
            self.sync()
            encoded = time.perf_counter()
            points = (
                np.asarray(prompt["points"], dtype=np.float32)
                if prompt["points"]
                else None
            )
            labels = (
                np.asarray(prompt["labels"], dtype=np.int32)
                if prompt["points"]
                else None
            )
            box = (
                np.asarray(prompt["box"], dtype=np.float32)
                if prompt["box"] is not None
                else None
            )
            masks, scores, logits = self.predictor.predict(
                point_coords=points, point_labels=labels, box=box,
                mask_input=mask_input, multimask_output=mask_input is None
            )
            self.sync()
        return (
            [(m.astype(np.uint8), float(s)) for m, s in zip(masks, scores)],
            logits,
            {
                "cache_hit": cached,
                "encode_s": encoded - start,
                "predict_s": time.perf_counter() - encoded,
                "total_s": time.perf_counter() - start,
            },
        )
