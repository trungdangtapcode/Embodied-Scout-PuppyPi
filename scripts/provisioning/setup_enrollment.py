"""Explicitly provision pinned original SAM-only registration; no inference/download on app start."""

import os
from pathlib import Path
import subprocess

from assets import prepare_checkpoint, prepare_source, run
from teach_and_find.config import Settings
from teach_and_find.perception.sam_image import SAM_REVISION, SAM_WEIGHT_SHA, verify_sam


def main():
    cfg = Settings().enrollment
    root = Path(__file__).resolve().parents[2]
    source = prepare_source(
        "https://github.com/facebookresearch/sam2", cfg.source, SAM_REVISION
    )
    prepare_checkpoint(
        "https://huggingface.co/facebook/sam2.1-hiera-tiny/resolve/de431c4043854a71d8101e17995dfe596bf101a5/sam2.1_hiera_tiny.pt",
        cfg.checkpoint,
        SAM_WEIGHT_SHA,
    )
    python = root / ".venv-tracking/bin/python"
    if not python.exists():
        run("uv", "venv", "--python", "3.12", str(python.parent.parent))
    # Add pinned dependencies without removing existing tracking packages. The
    # registration process imports SAM only, never initializes Cutie.
    run(
        "uv",
        "pip",
        "install",
        "--python",
        str(python),
        "-r",
        str(root / "requirements/tracking.txt"),
    )
    subprocess.run(
        [
            "uv",
            "pip",
            "install",
            "--python",
            str(python),
            "--no-deps",
            "--no-build-isolation",
            "-e",
            str(source),
        ],
        env=dict(os.environ, SAM2_BUILD_CUDA="0", SAM2_BUILD_ALLOW_ERRORS="0"),
        check=True,
    )
    verify_sam(source, cfg.checkpoint)
    print(
        "Pinned SAM source/checkpoint prepared. Run a registration-enabled host and the separate worker; setup is not inference evidence."
    )


if __name__ == "__main__":
    main()
