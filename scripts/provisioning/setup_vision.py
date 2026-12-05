"""Opt-in source, CPU environment and checkpoint installation; never run by tests."""

from pathlib import Path

from assets import prepare_checkpoint, prepare_source, run
from teach_and_find.config import Settings


def main():
    root = Path(__file__).resolve().parents[2]
    cfg = Settings().vision
    source = prepare_source(
        "https://github.com/THU-MIG/yoloe", cfg.upstream_path, cfg.upstream_revision
    )
    prepare_source(
        "https://github.com/facebookresearch/dinov2",
        cfg.descriptor_source,
        cfg.descriptor_revision,
    )
    prepare_checkpoint(
        f"https://huggingface.co/jameslahm/yoloe/resolve/{cfg.checkpoint_revision}/yoloe-v8s-seg.pt",
        cfg.checkpoint,
        cfg.checkpoint_sha256,
    )
    prepare_checkpoint(
        "https://dl.fbaipublicfiles.com/dinov2/dinov2_vits14/dinov2_vits14_pretrain.pth",
        cfg.descriptor_checkpoint,
        cfg.descriptor_sha256,
    )
    python = root / ".venv-vision/bin/python"
    if not python.exists():
        run("uv", "venv", "--python", "3.12", str(root / ".venv-vision"))
    run(
        "uv",
        "pip",
        "sync",
        "--python",
        str(python),
        "--index",
        "https://download.pytorch.org/whl/cpu",
        "--index-strategy",
        "unsafe-best-match",
        str(root / "requirements/vision-cpu.txt"),
    )
    run("uv", "pip", "install", "--python", str(python), "--no-deps", "-e", str(source))
    print(
        f"Both vision sources/checkpoints prepared: {cfg.upstream_revision}, {cfg.descriptor_revision}. Inference is not yet established."
    )


if __name__ == "__main__":
    main()
