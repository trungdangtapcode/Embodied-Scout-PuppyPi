"""Startup RPC lifecycle; real ROS/Gazebo acceptance remains separate."""
import threading
import time
import pytest
from robot_runtime.puppypi_sim.startup import startup_call


def test_startup_rpc_returns_original_result_and_exposes_original_failure():
    token = object()
    assert startup_call('ready', lambda: token, .2) is token
    def broken():
        raise ValueError('native service failed')
    with pytest.raises(RuntimeError, match='STARTUP_RPC_FAILED') as error:
        startup_call('list_controllers', broken, .2)
    assert isinstance(error.value.__cause__, ValueError)


def test_blocked_startup_rpc_has_deadline_and_no_replacement():
    release = threading.Event()
    calls = []
    def blocked():
        calls.append(1)
        release.wait(1)
    started = time.monotonic()
    try:
        with pytest.raises(RuntimeError, match='STARTUP_RPC_TIMEOUT'):
            startup_call('unpause', blocked, .03)
        assert time.monotonic() - started < .3
        assert calls == [1]
    finally:
        release.set()
