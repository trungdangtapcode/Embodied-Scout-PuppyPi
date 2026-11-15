"""Explicit synthetic software fixtures; never physical calibration evidence."""
import json
import math

import cv2
import numpy as np
import pytest
import yaml

from teach_and_find.calibration.measurement import measure_video, rigid_transform, relative_motion, summarize_trials
from teach_and_find.calibration.fitting import measured_trials, residuals


def test_relative_motion_is_in_initial_body_frame_and_retains_settling():
    start = np.eye(4); start[:2, :2] = [[0, -1], [1, 0]]
    end = start.copy(); end[1, 3] = .05
    assert relative_motion(start, end)["forward_m"] == pytest.approx(.05)
    with pytest.raises(ValueError, match="rigid"):
        rigid_transform(np.zeros((4, 4)))
    observations = [{"video_time_s": 0., "camera_from_body": start.tolist()},
                    {"video_time_s": 1., "camera_from_body": end.tolist()},
                    {"video_time_s": 2., "camera_from_body": start.tolist()}]
    trial = {"id": "fixture", "split": "fit", "start_s": 0., "release_s": 1., "settled_s": 2.}
    row = summarize_trials(observations, {"trials": [trial], "max_anchor_error_s": .02})[0]
    assert row["held"]["forward_m"] == pytest.approx(.05)
    assert row["settled"]["forward_m"] == 0
    assert summarize_trials(observations[:2], {"trials": [trial], "max_anchor_error_s": .02})[0]["status"] == "FAIL_MISSING_ANCHOR"


def test_actual_opencv_detector_and_pose_on_declared_rendered_video(tmp_path):
    K = np.array([[500., 0, 320], [0, 500, 240], [0, 0, 1]])
    camera = tmp_path / "camera.yaml"
    camera.write_text(yaml.safe_dump({"image_width": 640, "image_height": 480,
        "camera_matrix": {"data": K.ravel().tolist()},
        "distortion_model": "plumb_bob", "distortion_coefficients": {"data": [0.] * 5}}))
    video = tmp_path / "synthetic-tag.avi"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 10, (640, 480))
    assert writer.isOpened()
    marker = cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11), 7, 128)
    points = np.array([[-.05, .05, 0], [.05, .05, 0], [.05, -.05, 0], [-.05, -.05, 0]])
    try:
        for i in range(20):
            corners, _ = cv2.projectPoints(points, np.array([math.pi, .5, 0]), np.array([i * .002, 0, .45]), K, np.zeros(5))
            H = cv2.getPerspectiveTransform(np.float32([[0, 0], [127, 0], [127, 127], [0, 127]]), corners.reshape(4, 2).astype(np.float32))
            frame = cv2.warpPerspective(marker, H, (640, 480), borderValue=255)
            writer.write(cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR))
    finally:
        writer.release()
    plan = {"schema_version": 1, "camera_fixed": True, "body_from_tag": np.eye(4).tolist(),
            "tag_id": 7, "tag_size_m": .1,
            "evidence_environment": "synthetic_software_fixture",
            "body_from_tag_provenance": "Declared identity transform in generated unit fixture", "max_frames": 100,
            "maximum_reprojection_rms_px": 1., "minimum_pose_error_ratio": 1.1,
            "max_anchor_error_s": .02, "trials": [
                {"id": "rendered-fit", "split": "fit", "start_s": 0., "release_s": .5, "settled_s": .8},
                {"id": "rendered-validation", "split": "validation", "start_s": 1., "release_s": 1.5, "settled_s": 1.8}]}
    result = measure_video(video, camera, plan, tmp_path / "measurement.json")
    assert all(r["status"] == "MEASURED" for r in result["trials"])
    assert result["opencv_version"] == cv2.__version__
    assert len(result["video_sha256"]) == 64
    assert result["physical_fidelity"].startswith("UNVERIFIED")


def test_missing_split_and_wrong_trial_predictions_cannot_pass():
    with pytest.raises(ValueError, match="Both disjoint"):
        measured_trials({"source": "recorded_video_opencv_tag36h11_ippe_square",
            "trials": [{"status": "MEASURED", "trial": {"id": "x", "split": "fit"}}]})
    with pytest.raises(ValueError, match="identities"):
        residuals([{"trial": {"id": "x"}}], {}, {"forward_m": 1, "left_m": 1, "yaw_rad": 1})
