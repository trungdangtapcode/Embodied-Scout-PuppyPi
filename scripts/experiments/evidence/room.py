"""Cross-check recorded Scout jobs, paired WebSocket responses and map inputs."""

from __future__ import annotations

from collections import Counter
import gzip
from hashlib import sha256
from itertools import chain
import json
from math import isclose
from pathlib import Path


def read(path: Path):
    return json.loads(path.read_bytes())


def require(condition: bool, where: Path, reason: str) -> None:
    if not condition:
        raise ValueError(f"{where}: {reason}")


def check_jobs(root: Path) -> int:
    inputs = set()
    for path in sorted(root.glob("*/*/result.json")):
        run = read(path)
        for job in run.get("jobs", []):
            require(job["key"].isdecimal(), path, "invalid job key")
            name = path.parent / "inputs" / f"{job['key']}.json"
            require(name not in inputs, name, "duplicate job")
            inputs.add(name)
            record = read(name)
            image_hash = sha256(name.with_suffix(".jpg").read_bytes()).hexdigest()
            output = record["result"]
            require(
                image_hash == record["sha256"] == job["sha256"], name, "input digest"
            )
            require(
                record["id"] == job["id"] and record["frame_id"] == job["frame"],
                name,
                "source",
            )
            require(
                record["instruction"] == run["text"] == output["instruction"],
                name,
                "prompt",
            )
            require(
                output["stop"] == job["stop"]
                and len(output["waypoints"]) == job["waypoints"]
                and output["waypoints"][-1] == job["endpoint"],
                name,
                "prediction",
            )
    require(inputs == set(root.glob("*/*/inputs/*.json")), root, "orphaned input")
    first = read(root / "mission/forward/inputs/01.json")["result"]
    replay = read(root / "comparison/replay-original.json")
    for field in ("instruction", "waypoints", "raw_text", "stop"):
        require(first[field] == replay[field], root, f"original replay {field}")
    return len(inputs)


def check_pairs(root: Path, published: dict, originals: Path | None = None) -> dict:
    plan = read(root / "paired-plan.json")
    require(plan["queries"] == published["prompts"], root, "query set")
    with (root / "frames.jsonl").open() as stream:
        captured = {}
        for row in map(json.loads, stream):
            key = str(row["i"])
            require(key not in captured, root, "duplicate capture")
            captured[key] = row
    for key, receipt in plan["frames"].items():
        require(captured.get(key) == receipt, root, f"capture receipt {key}")
        if originals is not None:
            frame = originals / f"{int(key):04}.jpg"
            require(
                not frame.is_symlink()
                and sha256(frame.read_bytes()).hexdigest() == receipt["sha"],
                frame,
                "history input digest",
            )
    included = set()
    for frame in root.glob("*.jpg"):
        included.add(int(frame.stem))
        expected = plan["frames"][str(int(frame.stem))]["sha"]
        require(
            sha256(frame.read_bytes()).hexdigest() == expected,
            frame,
            "paired input digest",
        )
    cases = plan["cases"]
    expected = chain.from_iterable(
        ((index, i, f) for i, f in enumerate(case["ids"], 1))
        for index, case in enumerate(cases)
    )
    active = []
    count = 0
    with (root / "paired-results.jsonl").open() as stream:
        for (index, seq, frame), line in zip(expected, stream, strict=True):
            item = json.loads(line)
            case = cases[index]
            reply = item["reply"]
            tag = f"case {index} step {seq}"
            require(
                (item["case"], item["seq"], item["frame"]) == (index, seq, frame)
                and reply["seq"] == seq
                and reply["rc"] == 0,
                root,
                f"{tag} order or status",
            )
            require(
                item["sha"] == plan["frames"][str(frame)]["sha"]
                and all(item[k] == case[k] for k in ("clip", "kind", "key")),
                root,
                f"{tag} input",
            )
            left = len(case["ids"]) - seq
            every = case["query_every"]
            asked = left == 0 or (every > 0 and left % every == 0)
            require(
                asked == item["action"] == ("actions" in reply),
                root,
                f"{tag} query cadence",
            )
            if asked:
                active.append(item)
            count += 1
    require(included == {item["frame"] for item in active}, root, "query image set")
    outcomes = Counter()
    for item, query, analysis in zip(
        active, published["queries"], read(root / "paired-analysis.json"), strict=True
    ):
        reply = item["reply"]
        points = reply["actions"]["actions"]
        require(
            all(
                item[k] == query[k] == analysis[k]
                for k in ("case", "seq", "frame", "key")
            )
            and analysis["sha"] == item["sha"],
            root,
            "published source",
        )
        require(
            reply["stop"] == query["stop"]
            and reply["actions"]["step"] == item["seq"]
            and len(points) == 10
            and reply["waypoint_dt_s"] == 0.1
            and [round(v, 6) for v in points[-1]] == query["endpoint"],
            root,
            "published trajectory",
        )
        outcomes[query["gate"]] += 1
    require(
        outcomes == published["outcomes"]["current_gate"], root, "reported gate counts"
    )
    totals = {
        "next_requests": count,
        "non_empty_queries": len(active),
        "distinct_source_frames": len({item["sha"] for item in active}),
    }
    require(
        all(published[k] == v for k, v in totals.items()),
        root,
        "reported protocol totals",
    )
    return totals


def check_grids(root: Path, published: list[dict]) -> int:
    records = read(root / "grids/validated.json")
    seen = set()
    for item, summary in zip(records, published, strict=True):
        key, policy = item["case"], item["policy"]
        require((key, policy) not in seen, root, "duplicate grid record")
        seen.add((key, policy))
        (source,) = root.glob(f"*/{key}/navgrid.json.gz")
        raw = gzip.decompress(source.read_bytes())
        require(
            sha256(raw).hexdigest() == summary["grid_sha256"],
            source,
            "published grid hash",
        )
        require(
            all(
                item[k] == summary[k]
                for k in (
                    "case",
                    "policy",
                    "marker_count",
                    "reachable_boundary",
                    "connected",
                    "free",
                    "assigned_eligible",
                )
            ),
            source,
            "published grid statistics",
        )
        grid = json.loads(raw)
        path = root / "grids/launch" / key / f"{key}-{policy}.in"
        header, *markers = path.read_text().splitlines()
        width, height, scale, x, z, count, ox, oz = map(float, header.split())
        cells = grid["cells"]
        require(
            len(cells) == grid["height"] == height
            and all(len(row) == grid["width"] == width for row in cells),
            source,
            "grid dimensions",
        )
        require(
            sum(row.count(0) for row in cells) == item["free"]
            and len(grid["frontiers"]) == len(markers) == count == item["marker_count"],
            source,
            "cells or markers",
        )
        factor = {"nominal": 1.0, "scale": grid["metric_scale_est"]}[policy]
        require(
            isclose(scale, grid["resolution"] * factor)
            and isclose(scale, item["resolution"])
            and [x, z] == item["seed_xz"]
            and [ox, oz] == item["origin_xz"],
            path,
            "grid coordinates",
        )
    return len(seen)


def check_room(root: Path, originals: Path | None = None) -> dict:
    study = read(root.parent.parent / "2026-12-15-room-navigation-study/evidence.json")
    return {
        "jobs": check_jobs(root),
        "grids": check_grids(root, study["maps"]),
        **check_pairs(root / "paired", study["model"], originals),
    }
