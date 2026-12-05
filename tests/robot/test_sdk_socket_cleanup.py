"""Exercise the SDK teardown against real Linux sockets and file locks."""

import fcntl
import socket

import pytest

from deployment.simulation.sdk_socket import reclaim_sdk_socket


def test_cleanup_waits_for_the_owner_and_retains_the_lock_inode(tmp_path):
    path = tmp_path / "vendor-sdk.sock"
    lock = path.with_suffix(".lock")
    with lock.open("a") as owner, socket.socket(socket.AF_UNIX) as listener:
        fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        listener.bind(str(path))
        lock_inode = lock.stat().st_ino
        with pytest.raises(RuntimeError, match="still owns its socket"):
            reclaim_sdk_socket(tmp_path)
        assert path.is_socket()

    assert reclaim_sdk_socket(tmp_path)
    assert not path.exists()
    assert not reclaim_sdk_socket(tmp_path)
    assert lock.stat().st_ino == lock_inode


@pytest.mark.parametrize("symlink", [False, True])
def test_cleanup_refuses_to_remove_other_file_types(tmp_path, symlink):
    path = tmp_path / "vendor-sdk.sock"
    path.with_suffix(".lock").touch()
    if symlink:
        path.symlink_to(tmp_path / "missing-target")
    else:
        path.write_text("keep this file")
    inode = path.lstat().st_ino

    with pytest.raises(RuntimeError, match="non-socket SDK path"):
        reclaim_sdk_socket(tmp_path)
    assert path.lstat().st_ino == inode
