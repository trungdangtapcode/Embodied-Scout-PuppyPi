"""Selected host encoding must follow the supplied profile, not default settings."""
from dataclasses import asdict
from types import SimpleNamespace

import pytest

from teach_and_find.config import Settings

from deployment.simulation.operator_host import lock_session_store, serve, session_data_dir
from deployment.simulation.runtime_container import container_run_command, gazebo_cpu_resources


def test_container_applies_explicit_render_budget_without_relaxing_control(tmp_path):
    from dataclasses import replace
    cfg = replace(Settings().gazebo, relay_port=18769, software_render_threads=2)
    profile = asdict(cfg)
    command = container_run_command(profile, "owned-test", tmp_path, "sha256:fixture")
    assert command[command.index("--env") + 1] == "LP_NUM_THREADS=2"
    assert command[command.index("--cpus") + 1] == "8.0"
    assert command[command.index("--publish") + 1] == "127.0.0.1:18769:18769"
    assert command[-1] == "sha256:fixture"
    assert profile["maximum_step_s"] == .08
    assert profile["control_period_s"] == .02
    assert profile["camera_hz"] == 10
    assert profile["camera_width"] == 960
    assert profile["camera_height"] == 720


def test_explicit_cpu_period_preserves_the_gazebo_cpu_budget(tmp_path):
    from dataclasses import replace
    from deployment.simulation.compose_services import service_cpu_limit

    cfg = replace(Settings().gazebo, cpu_period_us=20000)
    resources = gazebo_cpu_resources(cfg.cpu_limit, cfg.cpu_period_us)
    assert resources == {"cpu_period": 20000, "cpu_quota": 160000}
    assert service_cpu_limit(resources) == cfg.cpu_limit
    command = container_run_command(asdict(cfg), "owned-test", tmp_path, "sha256:fixture")
    assert "--cpus" not in command
    assert command[command.index("--cpu-period") + 1] == "20000"
    assert command[command.index("--cpu-quota") + 1] == "160000"


@pytest.mark.parametrize("threads", [0, 17, True, 2.5, "2"])
def test_container_rejects_invalid_thread_limit_before_launch(tmp_path, threads):
    with pytest.raises(ValueError, match="Software render threads"):
        container_run_command({**asdict(Settings().gazebo), "software_render_threads": threads},
                              "owned-test", tmp_path, "sha256:fixture")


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


def test_registration_store_is_stable_and_explicit_paths_are_respected(tmp_path, monkeypatch):
    monkeypatch.delenv('TEACH_FIND_DATA_DIR', raising=False)
    profile = {'registration_enabled': True, 'registration_data_dir': str(tmp_path / 'durable')}
    assert session_data_dir(profile, tmp_path / 'run-one') == session_data_dir(profile, tmp_path / 'run-two')
    monkeypatch.setenv('TEACH_FIND_DATA_DIR', str(tmp_path / 'existing-library'))
    assert session_data_dir(profile, tmp_path / 'run') == tmp_path / 'existing-library'
    assert session_data_dir(profile, tmp_path / 'run', tmp_path / 'explicit') == tmp_path / 'explicit'


def test_managed_hosts_cannot_mutate_the_same_store_concurrently(tmp_path):
    first = lock_session_store(tmp_path)
    try:
        with pytest.raises(RuntimeError, match='owns this evidence store'):
            lock_session_store(tmp_path)
    finally:
        first.close()
    resumed = lock_session_store(tmp_path)
    resumed.close()
