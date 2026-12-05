"""Supervised SAM-only process. One active call and one coalesced pending prompt."""

from contextlib import ExitStack
import fcntl
import io
import json
import multiprocessing
import os
from pathlib import Path
import signal
import socket
import threading
import time

import numpy as np

from teach_and_find.config import Settings
from teach_and_find.inference.lifetime import reserve_host_slot, watch_supervisor
from teach_and_find.registration.service import EnrollmentService, decode, png, profile
from teach_and_find.errors import AssistantError
from teach_and_find.storage import EvidenceStore


def model_process(connection, cfg):
    try:

        def reject_network(*args, **kwargs):
            raise RuntimeError(
                "SAM_NETWORK_FORBIDDEN: provision original sources and weights before inference"
            )

        socket.socket.connect = reject_network
        from teach_and_find.perception.sam_image import SamImageModel

        model = SamImageModel(
            cfg.source, cfg.checkpoint, cfg.device, cfg.threads, cfg.cuda_budget_mib
        )
        connection.send(("ready", model.provenance))
        while True:
            task = connection.recv()
            if task is None:
                return
            if task == "clear":
                model.clear()
                continue
            payload, prompt, cache_key, prior = task
            from teach_and_find.registration.mask_editing import load_prior

            mask_input = load_prior(prior["payload"], prior["candidate"]) if prior else None
            rgb = decode(payload)
            masks, logits, metrics = model.select(
                rgb[:, :, ::-1].copy(), prompt, cache_key, mask_input=mask_input
            )
            candidates = []
            for mask, score in masks:
                if (
                    mask.shape != rgb.shape[:2]
                    or not np.isin(mask, [0, 1]).all()
                    or not np.isfinite(score)
                ):
                    raise AssistantError(
                        "ENROLLMENT_MASK_INVALID",
                        "Original predictor returned invalid mask evidence.",
                    )
                ys, xs = np.nonzero(mask)
                candidates.append(
                    {
                        "mask": png(mask * 255),
                        "model_mask_quality_score": score,
                        "foreground_pixels": int(mask.sum()),
                        "bbox": [
                            int(xs.min()),
                            int(ys.min()),
                            int(xs.max()) + 1,
                            int(ys.max()) + 1,
                        ]
                        if len(xs)
                        else None,
                    }
                )
            raw = io.BytesIO()
            np.savez_compressed(raw, logits=logits)
            connection.send(
                (
                    "result",
                    {
                        "candidates": candidates,
                        "logits": raw.getvalue(),
                        "metrics": metrics,
                        "provenance": model.provenance,
                    },
                )
            )
    except BaseException as error:
        try:
            connection.send(
                (
                    "error",
                    {
                        "code": getattr(error, "code", "SAM_EXECUTION_FAILED"),
                        "message": str(error),
                    },
                )
            )
        except (BrokenPipeError, EOFError):
            pass
    finally:
        connection.close()


class EnrollmentRunner:
    """Claim/infer/publish boundary; no DB transaction spans model work."""

    def __init__(self, settings, infer):
        self.settings, self.infer = settings, infer

    def tick(self, store):
        svc = EnrollmentService(store, self.settings)
        svc.expire()
        with store.db:
            store.db.execute("BEGIN IMMEDIATE")
            job = store.db.execute(
                "SELECT j.*,d.owner FROM enrollment_jobs j JOIN enrollment_drafts d ON d.id=j.draft_id WHERE j.status='pending' AND d.status='editing' AND j.revision=d.revision ORDER BY j.created_at LIMIT 1"
            ).fetchone()
            if not job:
                return False
            if json.loads(job["profile_json"]) != profile(self.settings.enrollment):
                raise AssistantError(
                    "ENROLLMENT_PROFILE_MISMATCH",
                    "Host and SAM worker profiles differ.",
                )
            store.db.execute(
                "UPDATE enrollment_jobs SET status='running',started_at=? WHERE id=?",
                (time.time(), job["id"]),
            )
            image = json.loads(
                store.db.execute(
                    "SELECT record_json FROM enrollment_images WHERE id=?",
                    (job["image_id"],),
                ).fetchone()[0]
            )
            canonical, _ = svc.blob(image["canonical_sha"])
        try:
            recipe = json.loads(job["request_json"])
            if (
                recipe.get("kind") != "sam"
                or recipe.get("version") not in (1, 2)
                or recipe.get("mode") not in ({"fresh"} if recipe["version"] == 1 else {"alternatives", "refine"})
            ):
                raise AssistantError("ENROLLMENT_REQUEST_UNSUPPORTED", "Unknown SAM request schema or mode; no substitute.")
            prior = None
            if recipe.get("mode") == "refine":
                parent = recipe["parent"]
                prior = {"payload": svc.blob(parent["logits_sha"])[0], "candidate": parent["candidate"]}
            args = (
                canonical,
                json.loads(job["prompt_json"]),
                (
                    job["owner"],
                    job["image_id"],
                    image["canonical_sha"],
                    image["decoder"],
                ),
            )
            result = self.infer(*args, prior) if recipe["version"] == 2 else self.infer(*args)
            result["request"] = recipe
            payload_size = len(result["logits"]) + sum(
                len(c["mask"]) for c in result["candidates"]
            )
            with store.db:
                store.db.execute("BEGIN IMMEDIATE")
                current = store.db.execute(
                    "SELECT * FROM enrollment_drafts WHERE id=?", (job["draft_id"],)
                ).fetchone()
                running_row = store.db.execute(
                    "SELECT status FROM enrollment_jobs WHERE id=?", (job["id"],)
                ).fetchone()
                if current is None or running_row is None:
                    return True  # Explicitly discarded draft; never resurrect it.
                running = running_row[0]
                if (
                    current["status"] != "editing"
                    or current["revision"] != job["revision"]
                    or current["expires_at"] < time.time()
                    or running != "running"
                ):
                    store.db.execute(
                        "UPDATE enrollment_jobs SET status='discarded' WHERE id=? AND status='running'",
                        (job["id"],),
                    )
                    return True
                if (
                    svc.draft_bytes(job["draft_id"]) + payload_size
                    > svc.cfg.evidence_bytes
                ):
                    raise AssistantError(
                        "ENROLLMENT_QUOTA", "Draft inference evidence budget exhausted."
                    )
                for c in result["candidates"]:
                    c["mask_sha"] = svc.put_blob(c.pop("mask"), "image/png")
                result["logits_sha"] = svc.put_blob(
                    result.pop("logits"), "application/octet-stream"
                )
                result.update(
                    source_image_sha=image["canonical_sha"], evidence_bytes=payload_size
                )
                store.db.execute(
                    "UPDATE enrollment_jobs SET status='ready',result_json=? WHERE id=?",
                    (json.dumps(result), job["id"]),
                )
        except Exception as error:
            detail = {
                "code": getattr(error, "code", "SAM_EXECUTION_FAILED"),
                "message": str(error),
            }
            with store.db:
                store.db.execute(
                    "UPDATE enrollment_jobs SET status=?,error_json=? WHERE id=? AND status='running'",
                    ("interrupted" if detail["code"] == "ENROLLMENT_CANCELLED" else "failed", json.dumps(detail), job["id"]),
                )
            # Storage quota is a draft failure, not permission to fabricate a mask.
            if not isinstance(error, AssistantError) or error.code not in {
                "ENROLLMENT_QUOTA"
            }:
                raise
        return True


def main():
    settings = Settings()
    cfg = settings.enrollment
    if not cfg.enabled:
        raise RuntimeError("Camera registration is disabled.")
    root = Path(settings.assistant.data_dir)
    root.mkdir(parents=True, exist_ok=True)
    stopped = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stopped.set())
    signal.signal(signal.SIGINT, lambda *_: stopped.set())
    watch_supervisor(stopped)
    state = {"status": "loading", "error": None}
    child = None
    with ExitStack() as ownership:
        reserve_host_slot(ownership)
        lock = ownership.enter_context((root / "interactive-model.lock").open("a"))
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if stopped.is_set():
            return
        with EvidenceStore(root) as store, store.db:
            store.db.execute(
                "UPDATE enrollment_jobs SET status='interrupted',error_json=? WHERE status IN ('running','pending')",
                (
                    json.dumps(
                        {
                            "code": "ENROLLMENT_WORKER_RESTARTED",
                            "message": "Selection interrupted; request a new preview.",
                        }
                    ),
                ),
            )

        def heartbeat():
            while not stopped.is_set():
                with EvidenceStore(root) as store, store.db:
                    store.db.execute(
                        "INSERT OR REPLACE INTO enrollment_worker VALUES(1,?,?,?,?,?)",
                        (
                            os.getpid(),
                            time.time(),
                            state["status"],
                            json.dumps(profile(cfg)),
                            json.dumps(state["error"]) if state["error"] else None,
                        ),
                    )
                stopped.wait(cfg.heartbeat_s)

        thread = threading.Thread(target=heartbeat, daemon=True)
        thread.start()
        try:
            context = multiprocessing.get_context("spawn")
            connection, child_connection = context.Pipe()
            child = context.Process(target=model_process, args=(child_connection, cfg))
            child.start()
            child_connection.close()

            def model_connection_error():
                child.join(timeout=0.1)
                if child.is_alive():
                    return AssistantError("SAM_PROCESS_CONNECTION_LOST", "Connection to the required SAM process was lost.")
                return AssistantError("SAM_PROCESS_EXITED", "Required SAM process exited.")

            def receive():
                deadline = time.monotonic() + cfg.job_timeout_s
                while not connection.poll(0.05):
                    if stopped.is_set():
                        raise AssistantError(
                            "ENROLLMENT_CANCELLED",
                            "Worker stopped before model completion.",
                        )
                    if not child.is_alive():
                        raise AssistantError(
                            "SAM_PROCESS_EXITED", "Required SAM process exited."
                        )
                    if time.monotonic() >= deadline:
                        raise AssistantError(
                            "SAM_DEADLINE_EXCEEDED",
                            "SAM computation exceeded its deadline; process will be terminated.",
                        )
                try:
                    kind, value = connection.recv()
                except (EOFError, OSError) as error:
                    raise model_connection_error() from error
                if kind == "error":
                    raise AssistantError(value["code"], value["message"])
                return value

            receive()
            state["status"] = "ready"
            print(
                "Registration worker ready: original SAM 2.1 tiny, no Cutie.",
                flush=True,
            )

            def infer(payload, prompt, cache_key, prior=None):
                try:
                    connection.send((payload, prompt, cache_key, prior))
                except (EOFError, OSError) as error:
                    raise model_connection_error() from error
                return receive()

            runner = EnrollmentRunner(settings, infer)
            cache_open = False
            while not stopped.is_set():
                with EvidenceStore(root) as store:
                    worked = runner.tick(store)
                    editing = (
                        store.db.execute(
                            "SELECT 1 FROM enrollment_drafts WHERE status='editing'"
                        ).fetchone()
                        is not None
                    )
                    if not editing and cache_open:
                        connection.send("clear")
                    cache_open = editing
                stopped.wait(cfg.polling_s)
        except Exception as error:
            if stopped.is_set():
                state.update(status="stopped", error=None)
            else:
                state.update(
                    status="error",
                    error={"code": getattr(error, "code", "SAM_WORKER_FAILED"), "message": str(error)},
                )
            print(json.dumps(state), flush=True)
            # Publish terminal failure, never restart on another device/model.
            with EvidenceStore(root) as store, store.db:
                store.db.execute(
                    "UPDATE enrollment_jobs SET status=?,error_json=? WHERE status IN ('running','pending')",
                    ("interrupted" if stopped.is_set() else "failed", json.dumps(state["error"] or {"code":"ENROLLMENT_WORKER_STOPPED","message":"Selection interrupted; request a new preview."})),
                )
        finally:
            if child is not None:
                if child.is_alive():
                    child.terminate()
                child.join(timeout=3)
                if child.is_alive():
                    child.kill()
                    child.join(timeout=3)
            stopped.set()
            thread.join(timeout=3)
            with EvidenceStore(root) as store, store.db:
                store.db.execute(
                    "UPDATE enrollment_worker SET status=?,error_json=?,seen_at=? WHERE id=1",
                    (
                        "error" if state["error"] else "stopped",
                        json.dumps(state["error"]) if state["error"] else None,
                        time.time(),
                    ),
                )

    if state["error"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
