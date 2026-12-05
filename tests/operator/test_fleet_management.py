import os
import stat
import sys

from fastapi import FastAPI
import pytest

from teach_and_find.mobile.fleet.private import local_request, private_listener


@pytest.mark.skipif(sys.platform != "linux", reason="Linux UNIX pathname socket limit")
def test_fleet_management_socket_inside_a_deep_checkout(tmp_path):
    management = tmp_path / ("nested-checkout-" * 8)
    management.mkdir(mode=0o700)
    endpoint = management / "supervisor.sock"
    assert len(os.fsencode(endpoint)) >= 108

    app = FastAPI()

    @app.get("/status/{robot}")
    async def status(robot: str):
        return {"robot": robot}

    with private_listener(app, endpoint):
        assert endpoint.is_socket()
        assert stat.S_IMODE(endpoint.stat().st_mode) == 0o600
        assert local_request(endpoint, "GET", "/status/bravo") == (200, {"robot": "bravo"})
    assert not endpoint.exists()
