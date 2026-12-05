"""Source calibration and inverse distortion direction, not physical quality."""

import cv2
import numpy as np
import pytest

from robot_runtime.puppypi_sim.camera_model import BrownCamera, load_camera_profile


def test_inverse_map_reprojects_to_distorted_output_pixels():
    model = BrownCamera(load_camera_profile("pi_backup_brown_v1"))
    # Independent forward projection checks the inverse-map direction at edges.
    y, x = np.meshgrid(np.arange(12, 480, 37), np.arange(12, 640, 41), indexing="ij")
    source = model.map[y, x].reshape(-1, 2).astype(float)
    xyz = np.column_stack(((source[:, 0] - model.render_K[0, 2]) / model.K[0, 0],
                           (source[:, 1] - model.render_K[1, 2]) / model.K[1, 1],
                           np.ones(len(source))))
    projected, _ = cv2.projectPoints(xyz, np.zeros(3), np.zeros(3), model.K, model.D)
    assert np.max(np.linalg.norm(projected.reshape(-1, 2) - np.column_stack((x.ravel(), y.ravel())), axis=1)) < .005
    assert model.render(np.zeros((model.render_height, model.render_width, 3), dtype=np.uint8)).shape == (480, 640, 3)
    # Overscan covers all output rays, including off-center lens corners.
    white = np.full((model.render_height, model.render_width, 3), 255, dtype=np.uint8)
    assert model.render(white).min() == 255
    with pytest.raises(ValueError, match="dimensions"):
        model.render(np.zeros((720, 960, 3), dtype=np.uint8))


def test_unknown_camera_profile_fails_and_explicit_ideal_is_distinct():
    assert load_camera_profile("authored_ideal_v1") is None
    with pytest.raises(ValueError, match="Unknown simulation camera"):
        load_camera_profile("unavailable_real_camera")
