"""Reclaim a stopped SDK's Unix socket under the guest's existing lock."""

import fcntl
import os
from pathlib import Path
import stat


def reclaim_sdk_socket(directory: Path) -> bool:
    socket_path = directory / "vendor-sdk.sock"
    if not os.path.lexists(socket_path):
        return False

    lock = socket_path.with_suffix(".lock")
    fd = os.open(lock, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise RuntimeError(f"SDK ownership lock is not a regular file: {lock}")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError(f"The SDK still owns its socket: {socket_path}") from error
        try:
            mode = socket_path.lstat().st_mode
        except FileNotFoundError:
            return False
        if not stat.S_ISSOCK(mode):
            raise RuntimeError(f"Refusing to remove a non-socket SDK path: {socket_path}")
        socket_path.unlink()
        return True
    finally:
        # Leave the lock inode in place for the next SDK session.
        os.close(fd)
