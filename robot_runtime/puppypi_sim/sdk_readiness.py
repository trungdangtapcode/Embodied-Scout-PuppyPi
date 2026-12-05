"""Check the SDK's published startup record and Unix listener without connecting."""

import json
import os
import stat
import sys


INITIAL_RECORD = "/out/vendor-sdk-initial.json"
SOCKET = "/out/vendor-sdk.sock"


def check():
    with open(INITIAL_RECORD, encoding="utf-8") as source:
        metadata = json.load(source)
    initial = metadata.get("initial") if isinstance(metadata, dict) else None
    if not isinstance(initial, dict) or not initial.get("session"):
        raise ValueError("Startup record has no SDK session.")
    try:
        mode = os.lstat(SOCKET).st_mode
    except FileNotFoundError as error:
        raise ValueError("The SDK socket path is missing.") from error
    if not stat.S_ISSOCK(mode):
        raise ValueError("The SDK socket path does not name a Unix socket.")
    with open("/proc/net/unix", encoding="utf-8") as sockets:
        for row in sockets:
            fields = row.split()
            if fields[3:6] == ["00010000", "0001", "01"] and fields[-1] == SOCKET:
                return
    raise ValueError("The SDK socket is not listening.")


def main():
    try:
        check()
    except (OSError, ValueError) as error:
        print(f"SDK readiness failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
