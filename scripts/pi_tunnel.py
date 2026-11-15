"""Expose the running physical console using the reviewed phone tunnel profile."""

import argparse
import os

from phone_session import CFG, cloudflared


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18082)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Invalid local console port")
    executable = cloudflared()
    environment = dict(os.environ)
    for key in ("TUNNEL_TOKEN", "TUNNEL_TOKEN_FILE", "TUNNEL_ID", "TUNNEL_NAME",
                "TUNNEL_ORIGIN_CERT", "TUNNEL_CONFIG"):
        environment.pop(key, None)
    os.execvpe(executable, [executable, "tunnel", "--config", "/dev/null",
        "--no-autoupdate", "--protocol", CFG.tunnel_protocol,
        "--edge-ip-version", CFG.tunnel_ip_version,
        "--url", f"http://127.0.0.1:{args.port}"], environment)


if __name__ == "__main__":
    main()
