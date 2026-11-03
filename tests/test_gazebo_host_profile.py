"""Selected host encoding must follow the supplied profile, not default settings."""
from dataclasses import asdict
from types import SimpleNamespace

import pytest

from teach_and_find.config import Settings

from scripts.gazebo_session import serve


def test_host_applies_selected_jpeg_profile_before_constructing_runtime(tmp_path, monkeypatch):
    import teach_and_find.mobile.api
    import teach_and_find.sim.gazebo_device
    import uvicorn

    observed = {}

    def runtime(cfg):
        observed['quality'] = cfg.mobile.jpeg_quality
        observed['width'] = cfg.gazebo.camera_width
        observed['max_age'] = cfg.mobile.max_frame_age_s
        observed['poll_s'] = cfg.mobile.frame_poll_s
        return object()

    monkeypatch.setattr(teach_and_find.sim.gazebo_device, 'GazeboRuntime', runtime)
    monkeypatch.setattr(teach_and_find.mobile.api, 'create_app',
                        lambda cfg, runtime: SimpleNamespace(state=SimpleNamespace(
                            sessions=SimpleNamespace(token='explicit-test-fixture'))))
    monkeypatch.setattr(uvicorn, 'run', lambda *args, **kwargs: None)
    serve({**asdict(Settings().gazebo), 'stream_jpeg_quality': 50}, tmp_path, 18767, 18082)
    assert observed == {'quality': 50, 'width': 960, 'max_age': 1.0, 'poll_s': 0.1}


@pytest.mark.parametrize('quality', [0, 101, True])
def test_host_rejects_invalid_encoding_without_starting_a_runtime(tmp_path, quality):
    with pytest.raises(ValueError, match='JPEG quality'):
        serve({**asdict(Settings().gazebo), 'stream_jpeg_quality': quality}, tmp_path, 18767, 18082)
    assert not (tmp_path / 'pairing-code.txt').exists()
