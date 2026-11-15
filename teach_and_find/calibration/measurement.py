"""Original OpenCV tag36h11 detection/IPPE pose, with explicit measurement gates."""

import hashlib
import json
import math
from pathlib import Path

import cv2
import numpy as np
import yaml

from teach_and_find.apriltag_pose import AprilTagPoseEstimator
from teach_and_find.config import CameraSettings


def file_digest(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_intrinsics(path):
    raw = Path(path).read_bytes()
    data = yaml.safe_load(raw)
    if data["distortion_model"] != "plumb_bob":
        raise ValueError("Measurement requires plumb_bob camera calibration")
    K = np.asarray(data["camera_matrix"]["data"], dtype=float).reshape(3, 3)
    D = tuple(data["distortion_coefficients"]["data"])
    return CameraSettings(width=data["image_width"], height=data["image_height"],
                          fx=K[0, 0], fy=K[1, 1], cx=K[0, 2], cy=K[1, 2], dist_coeffs=D), hashlib.sha256(raw).hexdigest()


def rigid_transform(value):
    T = np.asarray(value, dtype=float)
    if (T.shape != (4, 4) or not np.isfinite(T).all()
            or not np.allclose(T[3], [0, 0, 0, 1])
            or not np.allclose(T[:3, :3].T @ T[:3, :3], np.eye(3), atol=1e-6)
            or abs(np.linalg.det(T[:3, :3]) - 1) > 1e-6):
        raise ValueError("Expected a finite rigid body_from_tag transform")
    return T


def relative_motion(start, end):
    delta = np.linalg.inv(rigid_transform(start)) @ rigid_transform(end)
    return {"forward_m": float(delta[0, 3]), "left_m": float(delta[1, 3]),
            "up_m": float(delta[2, 3]), "yaw_rad": math.atan2(delta[1, 0], delta[0, 0])}


def summarize_trials(observations, plan):
    accepted = [r for r in observations if r.get("camera_from_body") is not None]
    result = []
    for trial in plan["trials"]:
        if trial["split"] not in ("fit", "validation"):
            raise ValueError("Every trial requires a predeclared fit/validation split")
        times = [trial[k] for k in ("start_s", "release_s", "settled_s")]
        if not times[0] < times[1] < times[2]:
            raise ValueError("Trial times must include ordered start, release and settled phases")
        anchors = []
        for t in times:
            nearby = min(accepted, key=lambda x: abs(x["video_time_s"] - t)) if accepted else None
            if nearby is None or abs(nearby["video_time_s"] - t) > plan["max_anchor_error_s"]:
                anchors = []
                break
            anchors.append(nearby)
        record = {"trial": trial, "status": "MEASURED" if anchors else "FAIL_MISSING_ANCHOR"}
        if anchors:
            record.update(held=relative_motion(anchors[0]["camera_from_body"], anchors[1]["camera_from_body"]),
                          settled=relative_motion(anchors[0]["camera_from_body"], anchors[2]["camera_from_body"]),
                          anchor_times_s=[a["video_time_s"] for a in anchors])
        result.append(record)
    return result


def measure_video(video, calibration, plan, output):
    if plan["schema_version"] != 1 or plan.get("camera_fixed") is not True:
        raise ValueError("A versioned plan with an explicitly fixed observer camera is required")
    mounting = plan.get("body_from_tag_provenance", "")
    environment = plan.get("evidence_environment")
    if not mounting or mounting.startswith("UNVERIFIED"):
        raise ValueError("Replace the template with recorded tag mounting measurements")
    if environment not in ("physical_video", "synthetic_software_fixture"):
        raise ValueError("Explicit physical-video or synthetic-fixture provenance required")
    body_from_tag = rigid_transform(plan["body_from_tag"])
    size = float(plan["tag_size_m"])
    if not math.isfinite(size) or size <= 0:
        raise ValueError("Physical black-square tag size must be positive")
    camera, calibration_hash = load_intrinsics(calibration)
    detector = AprilTagPoseEstimator(camera, tag_size_overrides={plan["tag_id"]: size})
    half = size / 2
    points = np.array([[-half, half, 0], [half, half, 0], [half, -half, 0], [-half, -half, 0]])
    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened():
        raise ValueError("Cannot open measurement video")
    observations = []
    previous = -1.
    try:
        while len(observations) < plan["max_frames"]:
            ok, frame = capture.read()
            if not ok:
                break
            stamp = float(capture.get(cv2.CAP_PROP_POS_MSEC)) / 1000
            if not math.isfinite(stamp) or stamp <= previous:
                raise ValueError("Video decoder did not provide strictly increasing timestamps")
            previous = stamp
            if frame.shape[:2] != (camera.height, camera.width):
                raise ValueError("Video pixels differ from observer camera calibration")
            row = {"video_time_s": stamp, "camera_from_body": None, "status": "TAG_NOT_FOUND"}
            tags = detector.detect(frame, undistort=True)
            tags = [t for t in tags if t.tag_id == plan["tag_id"]]
            if len(tags) == 1:
                tag = tags[0]
                count, rvecs, tvecs, errors = cv2.solvePnPGeneric(
                    points, tag.corners_px.astype(float), detector.camera_matrix,
                    detector.dist_coeffs, flags=cv2.SOLVEPNP_IPPE_SQUARE)
                candidates = []
                for rvec, tvec, error in zip(rvecs, tvecs, errors):
                    if float(tvec.reshape(-1)[2]) > 0 and np.isfinite(tvec).all():
                        candidates.append((float(np.asarray(error).ravel()[0]), rvec, tvec))
                candidates.sort(key=lambda c: c[0])
                row["status"] = "POSE_REJECTED"
                if candidates:
                    best, rv, tv = candidates[0]
                    row["reprojection_rms_px"] = best
                    row["ambiguity_ratio"] = candidates[1][0] / max(best, 1e-9) if len(candidates) > 1 else None
                    ambiguous = len(candidates) > 1 and row["ambiguity_ratio"] < plan["minimum_pose_error_ratio"]
                    if best <= plan["maximum_reprojection_rms_px"] and not ambiguous:
                        T = np.eye(4); T[:3, :3] = cv2.Rodrigues(rv)[0]; T[:3, 3] = tv.reshape(3)
                        row.update(camera_from_body=(T @ np.linalg.inv(body_from_tag)).tolist(), status="MEASURED")
                    elif ambiguous:
                        row["status"] = "AMBIGUOUS_PLANAR_POSE"
            observations.append(row)
        else:
            raise ValueError("Measurement frame budget exhausted; no truncated success")
    except BaseException as error:
        Path(output).write_text(json.dumps({"schema_version": 1, "status": "FAIL",
            "error": repr(error), "observations": observations, "plan": plan}, indent=2))
        raise
    finally:
        capture.release()
    result = {"schema_version": 1, "source": "recorded_video_opencv_tag36h11_ippe_square",
              "evidence_environment": environment, "mounting_provenance": mounting,
              "opencv_version": cv2.__version__, "video_sha256": file_digest(video),
              "calibration_sha256": calibration_hash, "plan": plan,
              "timestamp_basis": "decoder_reported_video_position_not_host_receipt_or_hardware_sync",
              "observations": observations, "trials": summarize_trials(observations, plan),
              "physical_fidelity": "UNVERIFIED; measurement gates do not qualify simulator fidelity"}
    Path(output).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result
