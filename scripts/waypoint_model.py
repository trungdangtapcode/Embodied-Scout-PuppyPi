"""Prepare or run the pinned original MiniCPM snapshot server, never DAM.

No robot transport is imported. Failures are retained; no CPU/dtype fallback.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
import signal
from pathlib import Path
import subprocess
import sys
import threading
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from teach_and_find.config import WaypointSettings
from teach_and_find.waypoints import (
    PROFILE,
    SOURCE_REVISION,
    MODEL_REVISION,
    MiniCPMHTTP,
)

ASSETS = {
    "task": ("openbmb/MiniCPM-RobotTrack", MODEL_REVISION),
    "dino": (
        "facebook/dinov3-vits16-pretrain-lvd1689m",
        "114c1379950215c8b35dfcd4e90a5c251dde0d32",
    ),
    "siglip": (
        "google/siglip-so400m-patch14-384",
        "9fdffc58afc957d1a03a25b10dba0329ab15c2a3",
    ),
}


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def record(settings, **values):
    value = {
        "utc": datetime.now(timezone.utc).isoformat(),
        "profile": PROFILE,
        "dam_enabled": False,
        **values,
    }
    path = ROOT / settings.startup_file
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)
    print(json.dumps(value), flush=True)
    return value


def source(settings):
    path = ROOT / settings.source_dir
    revision = subprocess.check_output(
        ["git", "-C", str(path), "rev-parse", "HEAD"], text=True
    ).strip()
    if (
        revision != SOURCE_REVISION
        or subprocess.check_output(
            ["git", "-C", str(path), "status", "--porcelain"], text=True
        ).strip()
    ):
        raise ValueError(
            "Original MiniCPM checkout revision or clean-state check failed"
        )
    return path


def setup(settings):
    path = ROOT / settings.source_dir
    if not path.exists():
        subprocess.run(
            [
                "git",
                "clone",
                "--filter=blob:none",
                "--sparse",
                "https://github.com/OpenBMB/MiniCPM-Robot",
                str(path),
            ],
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(path), "sparse-checkout", "set", "MiniCPM-RobotTrack"],
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(path), "checkout", "--detach", SOURCE_REVISION],
            check=True,
        )
    source(settings)
    environment = ROOT / ".venv-waypoints"
    if not environment.exists():
        subprocess.run(["uv", "venv", "--python", "3.10", str(environment)], check=True)
    python = environment / "bin/python"
    subprocess.run(
        [
            str(python),
            "-c",
            "import sys; assert sys.version_info[:2] == (3,10), 'Use the isolated Python 3.10 environment'",
        ],
        check=True,
    )
    subprocess.run(
        [
            "uv",
            "pip",
            "install",
            "--python",
            str(python),
            "--extra-index-url",
            "https://download.pytorch.org/whl/cu124",
            "-r",
            str(ROOT / "requirements/waypoints.txt"),
        ],
        check=True,
    )
    subprocess.run(
        [str(python), str(Path(__file__).resolve()), "fetch"], check=True, cwd=ROOT
    )


def fetch(settings):
    from huggingface_hub import HfApi, snapshot_download

    assets = {}
    for name, (repo, revision) in ASSETS.items():
        directory = ROOT / settings.model_dir / name
        snapshot_download(
            repo,
            revision=revision,
            local_dir=str(directory),
            allow_patterns=[
                "*.json",
                "*.py",
                "*.model",
                "*.txt",
                "*.safetensors",
                "LICENSE*",
                "README.md",
            ],
        )
        metadata = HfApi().model_info(repo, revision=revision, files_metadata=True)
        files = {}
        for item in metadata.siblings:
            local = directory / item.rfilename
            if not local.is_file():
                continue
            checksum = digest(local)
            lfs_sha = getattr(item.lfs, "sha256", None)
            if lfs_sha and checksum != lfs_sha:
                raise ValueError(f"Checkpoint digest mismatch: {name}/{item.rfilename}")
            files[item.rfilename] = {"sha256": checksum, "bytes": local.stat().st_size}
        if not any(name.endswith(".safetensors") for name in files):
            raise ValueError(f"Missing original tensor files for {repo}")
        assets[name] = {"repo": repo, "revision": revision, "files": files}
    manifest = ROOT / settings.model_dir / "manifest.json"
    manifest.write_text(
        json.dumps({"source_revision": SOURCE_REVISION, "assets": assets}, indent=2)
        + "\n"
    )
    print(f"Original source and checkpoint assets prepared: {manifest}")


def capacity(settings):
    output = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=index,uuid,memory.free",
            "--format=csv,noheader,nounits",
        ],
        text=True,
    )
    devices = []
    for line in output.strip().splitlines():
        index, uuid, free = [v.strip() for v in line.split(",")]
        devices.append(
            {"index": int(index), "uuid": uuid, "free_bytes": int(free) * 1024**2}
        )
    if os.environ.get("CUDA_VISIBLE_DEVICES"):
        requested = os.environ["CUDA_VISIBLE_DEVICES"].split(",")
        devices = [
            d for d in devices if d["uuid"] in requested or str(d["index"]) in requested
        ]
    if not devices:
        raise ValueError("No explicitly visible CUDA device")
    selected = max(devices, key=lambda d: d["free_bytes"])
    return selected


def run(settings):
    MiniCPMHTTP(settings)  # Validate the same loopback origin used by the host.
    port = urlsplit(settings.worker_url).port or 80
    checkout = source(settings)
    selected = capacity(settings)
    if (
        selected["free_bytes"]
        <= settings.nominal_weight_bytes + settings.runtime_reserve_bytes
    ):
        record(
            settings,
            ready=False,
            code="WAYPOINT_GPU_CAPACITY",
            message="Free VRAM is below the experiment admission budget: estimated original mixed-precision weights plus an explicit 512 MiB reserve. This is not a measured model peak or an observed OOM. No model was loaded.",
            gpu=selected,
            nominal_weight_bytes=settings.nominal_weight_bytes,
            runtime_reserve_bytes=settings.runtime_reserve_bytes,
            budget_is_measured_peak=False,
        )
        return 2
    environment_python = ROOT / ".venv-waypoints/bin/python"
    if Path(sys.prefix).resolve() != (ROOT / ".venv-waypoints").resolve():
        if not environment_python.exists():
            raise ValueError(
                "Run make waypoint-setup to prepare the isolated model environment"
            )
        env = dict(
            os.environ,
            CUDA_VISIBLE_DEVICES=selected["uuid"],
            OMP_NUM_THREADS="2",
            MKL_NUM_THREADS="2",
            OPENBLAS_NUM_THREADS="2",
        )
        child = subprocess.Popen(
            [str(environment_python), str(Path(__file__).resolve()), "run"],
            env=env,
            cwd=ROOT,
            start_new_session=True,
        )
        try:
            return child.wait()
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=5)
    record(
        settings,
        ready=False,
        code="WAYPOINT_STARTING",
        message="Validating complete pinned assets and loading the original CUDA models.",
    )
    manifest_path = ROOT / settings.model_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    for name, (repo, revision) in ASSETS.items():
        asset = manifest["assets"][name]
        if asset["repo"] != repo or asset["revision"] != revision:
            raise ValueError("Checkpoint manifest identity mismatch")
        for file, info in asset["files"].items():
            if digest(ROOT / settings.model_dir / name / file) != info["sha256"]:
                raise ValueError(f"Original asset changed: {name}/{file}")
    os.environ.update(
        CUDA_VISIBLE_DEVICES=selected["uuid"],
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        DINOV3_MODEL_PATH=str(ROOT / settings.model_dir / "dino"),
        SIGLIP_MODEL_PATH=str(ROOT / settings.model_dir / "siglip"),
    )
    import torch

    if not torch.cuda.is_available():
        raise ValueError("Requested CUDA unavailable; no CPU fallback")
    torch.set_num_threads(2)
    torch.set_num_interop_threads(2)
    example = (
        checkout
        / "MiniCPM-RobotTrack/realworld/sample/http_minicpm_robot_track_server.py"
    )
    sys.path.insert(0, str(example.parent))
    spec = importlib.util.spec_from_file_location("original_minicpm_server", example)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024
    args = module.build_parser().parse_args(
        [
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--device",
            "cuda:0",
            "--model_dir",
            str(ROOT / settings.model_dir / "task"),
            "--overlay-mode",
            "off",
        ]
    )
    module.server_args = args
    module.agent = module.MiniCPMRobotTrackRealworldAgent(args)
    module.agent._ensure_vision_cache()
    module.agent.reset()
    provenance = {
        "ready": True,
        "profile": PROFILE,
        "source_revision": SOURCE_REVISION,
        "model_revision": MODEL_REVISION,
        "dam_enabled": False,
        "device": str(module.agent.device),
        "checkpoint_manifest_sha256": digest(manifest_path),
        "history_mode": "reset_each_snapshot_31_padded_slots",
    }
    if module.agent.device.type != "cuda":
        raise ValueError("Original server selected a non-CUDA device; reject")
    from flask import g, jsonify, request

    admission = threading.Lock()

    @module.app.route("/puppypi/provenance")
    def identity():
        return jsonify(provenance)

    @module.app.before_request
    def guard():
        if request.path != "/eval_dual":
            return None
        if not admission.acquire(blocking=False):
            return jsonify(error="WAYPOINT_BUSY"), 409
        g.waypoint_admitted = True
        payload = json.loads(request.form.get("json", "{}"))
        instruction = payload.get("instruction")
        if (
            payload.get("reset") is not True
            or not isinstance(instruction, str)
            or not instruction.strip()
            or len(instruction) > 2000
        ):
            return jsonify(error="WAYPOINT_QUERY_INVALID"), 422
        if "image" not in request.files:
            return jsonify(error="WAYPOINT_IMAGE_REQUIRED"), 422
        if len(
            module.agent.tokenizer(instruction, add_special_tokens=True)["input_ids"]
        ) > int(module.agent.model.config.max_text_tokens):
            return jsonify(
                error="WAYPOINT_QUERY_TOO_LONG",
                message="Instruction exceeds the original tokenizer budget; shorten it explicitly.",
            ), 422
        # Upstream reset clears visual history but not its per-query GPU token
        # cache. Snapshot requests are independent; bound this lifecycle without
        # altering tokenization, model preprocessing or prediction semantics.
        module.agent._prompt_token_cache.clear()

    @module.app.teardown_request
    def release(_error):
        if getattr(g, "waypoint_admitted", False):
            admission.release()

    record(settings, **provenance)
    try:
        module.app.run(host="127.0.0.1", port=port, threaded=True, use_reloader=False)
    finally:
        record(
            settings,
            ready=False,
            code="WAYPOINT_WORKER_STOPPED",
            message="Model server stopped; no automatic restart.",
        )
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["setup", "fetch", "run", "doctor"])
    args = parser.parse_args()
    settings = WaypointSettings()

    def interrupted(_signal, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupted)
    try:
        if args.command == "setup":
            setup(settings)
        elif args.command == "fetch":
            fetch(settings)
        elif args.command == "doctor":
            record(
                settings,
                ready=False,
                code="WAYPOINT_CAPACITY_SNAPSHOT",
                gpu=capacity(settings),
                nominal_weight_bytes=settings.nominal_weight_bytes,
                runtime_reserve_bytes=settings.runtime_reserve_bytes,
            )
        else:
            return run(settings)
    except KeyboardInterrupt:
        record(
            settings,
            ready=False,
            code="WAYPOINT_WORKER_STOPPED",
            message="Interrupted; owned child is stopped, no automatic restart.",
        )
        return 130
    except Exception as error:
        record(
            settings,
            ready=False,
            code="WAYPOINT_STARTUP_FAILED",
            message=f"{type(error).__name__}: {error}",
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
