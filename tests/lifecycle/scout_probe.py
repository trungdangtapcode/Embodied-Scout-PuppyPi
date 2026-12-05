import argparse
import fcntl
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import time
from urllib.error import URLError
import urllib.request
from uuid import uuid4

SUITE = Path(__file__).resolve().parent
REPO = SUITE.parents[1]
ROOT = REPO / "runs" / f"lifecycle-scout-{uuid4().hex[:10]}"
ROOT.mkdir(parents=True)
print(f"Evidence: {ROOT}", flush=True)
BASE = "http://127.0.0.1:18181"
ADMIN = "http://127.0.0.1:18184"
PORTS = (18181, 18183, 18184)
STORE = ROOT / "gazebo-store"
ENV = dict(
    os.environ, CUDA_VISIBLE_DEVICES="-1", PUPPYPI_APP_STATIC_DIR=str(ROOT / "client")
)
for feature in ("MEMORY", "VISION", "TRACKING", "ENROLLMENT", "SEARCH", "WAYPOINT"):
    ENV[f"PUPPYPI_{feature}_ENABLED"] = "0"
ENV.pop("PUPPYPI_OPERATOR_TOKEN", None)
RESULTS = []
SESSIONS = []
SAVED = None
FRAME_SOURCES = set()


def docker(*args, required=True):
    result = subprocess.run(
        ["docker", *args], capture_output=True, text=True, timeout=18
    )
    if required:
        result.check_returncode()
    return result


def port_live(port):
    with socket.socket() as sock:
        sock.settimeout(0.15)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def api_client():
    return urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
    )


def request(client, url, path, body=None):
    headers = {"Origin": url, "Content-Type": "application/json"}
    payload = None if body is None else json.dumps(body).encode()
    with client.open(
        urllib.request.Request(url + path, payload, headers=headers), timeout=2
    ) as response:
        content = response.read()
        return (
            json.loads(content)
            if response.headers.get_content_type() == "application/json"
            else content,
            response.headers,
        )


def until(check, timeout=32):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = check()
        if value:
            return value
        time.sleep(0.2)
    raise TimeoutError(f"{check.__name__} did not pass after {timeout} s")


def run_names(run):
    return [f"puppypi-gazebo-{run.name}", f"puppypi-vendor-sdk-{run.name}"]


class Probe:
    def __init__(
        self, label, *, occupied_admin=False, store=STORE, scene="furnished_room_v1"
    ):
        assert not any(port_live(port) for port in PORTS[:2])
        assert port_live(PORTS[-1]) == occupied_admin
        self.log_path = ROOT / f"scout-{label}.log"
        self.store = store
        args = [
            sys.executable,
            str(REPO / "scripts/gazebo_session.py"),
            "run",
            "--app-port",
            "18181",
            "--relay-port",
            "18183",
            "--admin-port",
            "18184",
            "--admin-static-dir",
            str(ROOT / "admin"),
            "--backend",
            "hiwonder_sdk_qemu_v1",
            "--sdk-profile",
            "joystick-autogait",
            "--physical-model",
            "vendor_cad_v1",
            "--scene",
            scene,
            "--control-window-s",
            "2.5",
            "--frame-max-age-s",
            "2.5",
            "--render-threads",
            "2",
            "--jpeg-quality",
            "80",
            "--data-dir",
            str(store),
        ]
        self.args = args
        self.started = time.monotonic()
        with self.log_path.open("wb") as log:
            self.proc = subprocess.Popen(
                args,
                cwd=REPO,
                env=ENV,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        self.client = api_client()
        self.paired = False
        self.run = None
        SESSIONS.append(self)

    def resolve_run(self):
        matches = re.search(r"Session artifacts: (.+)", self.log_path.read_text())
        if matches:
            self.run = Path(matches[1])
        return self.run

    def status_ready(self):
        state, _ = request(self.client, BASE, "/api/state")
        control = state["control"]
        if (
            control["ready"]
            and not control["armed"]
            and control["stop_acknowledged"]
            and not state["simulation"]["fault"]
        ):
            data, headers = request(self.client, BASE, "/api/frame.jpg")
            if (
                data.startswith(b"\xff\xd8")
                and state["telemetry"]["measured_pose"]["fresh"]
            ):
                return state, data, headers["X-Frame-Id"]

    def ready(self):
        def ready():
            if self.proc.poll() is not None:
                raise RuntimeError(
                    f"Launcher exited {self.proc.returncode}; see {self.log_path.name}"
                )
            run = self.resolve_run()
            if run is None or not (run / "pairing-code.txt").exists():
                return None
            try:
                if not self.paired:
                    request(
                        self.client,
                        BASE,
                        "/api/session",
                        {"token": (run / "pairing-code.txt").read_text().strip()},
                    )
                    self.paired = True
                return self.status_ready()
            except (URLError, TimeoutError, ConnectionError):
                return None

        state, jpeg, frame_id = until(ready)
        assert (
            state["simulation"]["backend_status"]["callback"] == "VelocityAutogaitFun"
        )
        assert (
            state["simulation"]["backend_status"]["servo_policy"]["method"]
            == "original_sdk_output_and_board_setPulse_v1"
        )
        admin = api_client()
        request(
            admin,
            ADMIN,
            "/api/session",
            {"token": (self.run / "admin-access-code.txt").read_text().strip()},
        )
        inventory, _ = request(admin, ADMIN, "/api/modules")
        assert (
            next(row for row in inventory["modules"] if row["id"] == "drive")["status"]
            == "ready"
        )
        return {
            "ready_s": round(time.monotonic() - self.started, 3),
            "frame_id": frame_id,
            "jpeg_bytes": len(jpeg),
            "admin_modules": len(inventory["modules"]),
            "owned_containers": [
                docker("inspect", "-f", "{{.Id}}", name).stdout.strip()
                for name in run_names(self.run)
            ],
        }

    def residual(self):
        run = self.resolve_run()
        if run is None:
            return []
        items = []
        for name in run_names(run):
            state = docker(
                "inspect",
                "-f",
                '{{index .Config.Labels "io.puppypi.owner"}}',
                name,
                required=False,
            )
            if state.returncode == 0:
                assert state.stdout.strip() == "embodied-scout"
                items.append(name)
        return items

    def shutdown(self, signum=signal.SIGINT):
        assert self.proc.poll() is None
        start = time.monotonic()
        self.proc.send_signal(signum)
        exit_code = self.proc.wait(timeout=27)
        if signum == signal.SIGKILL:
            try:
                until(self.released, timeout=15)
            except TimeoutError:
                pass
        residual = self.residual()
        return {
            "exit": exit_code,
            "stop_s": round(time.monotonic() - start, 3),
            "containers_left": residual,
            "ports_left": [port for port in PORTS if port_live(port)],
        }

    def released(self):
        if self.residual() or any(map(port_live, PORTS)):
            return False
        with (self.store / "gazebo-session.lock").open("rb") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return False
        return True

    def cleanup(self):
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGINT)
            try:
                self.proc.wait(timeout=25)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=4)
        if self.residual():
            for name in self.residual():
                with (ROOT / f"{name}-before-cleanup.log").open("wb") as target:
                    subprocess.run(
                        ["docker", "logs", "--tail", "150", name],
                        stdout=target,
                        stderr=subprocess.STDOUT,
                        timeout=4,
                    )
                docker("rm", "-f", name)
        try:
            os.killpg(self.proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass

    def snapshot_hash(self, snapshot_id):
        image, _ = request(self.client, BASE, f"/api/recordings/{snapshot_id}/frames/0")
        assert image.startswith(b"\xff\xd8")
        return hashlib.sha256(image).hexdigest()


def scenario(name, fn):
    try:
        result = {"scenario": name, "passed": True, **fn()}
    except Exception as exc:
        result = {"scenario": name, "passed": False, "error": repr(exc)}
    RESULTS.append(result)
    print(json.dumps(result), flush=True)


def browser_command(session, mode, label, snapshot_id, snapshot_digest=""):
    return [
        "node",
        str(SUITE / "scout_browser.mjs"),
        str(session.run),
        BASE,
        mode,
        str(ROOT / f"{label}.png"),
        str(snapshot_id),
        snapshot_digest,
    ]


def browser(session, mode, snapshot_id="", *, label=None, snapshot_digest=""):
    label = label or mode
    result = subprocess.run(
        browser_command(session, mode, label, snapshot_id, snapshot_digest),
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=48,
    )
    (ROOT / f"{label}.log").write_text(result.stdout + result.stderr)
    if result.returncode:
        raise AssertionError(
            f"Browser journey {label} failed; see {label}.log and {label}-failure.png"
        )
    return json.loads(result.stdout)


def normal(cycle, *, mode=None):
    global SAVED
    session = Probe(f"cycle-{cycle}")
    try:
        info = session.ready()
        source = info["frame_id"].split(":")[0]
        assert source not in FRAME_SOURCES, "A restart must publish a new camera source"
        FRAME_SOURCES.add(source)
        if mode == "capture":
            view = browser(session, mode)
            SAVED = view["id"], session.snapshot_hash(view["id"])
            info["browser_capture"] = view
        elif SAVED:
            assert session.snapshot_hash(SAVED[0]) == SAVED[1]
            info["capture_preserved"] = True
        if mode == "drive-and-replay":
            assert SAVED, "The browser capture is required as a prerequisite"
            info["browser_drive_and_replay"] = browser(session, mode, SAVED[0], snapshot_digest=SAVED[1])
        stopped = session.shutdown()
        assert (
            stopped["exit"] == 0
            and not stopped["containers_left"]
            and not stopped["ports_left"]
        ), stopped
        return {"run": str(session.run.relative_to(REPO)), **info, **stopped}
    finally:
        session.cleanup()


def sdk_exit():
    session = Probe("sdk-exit")
    try:
        frame_before = session.ready()["frame_id"]
        sdk_name = run_names(session.run)[1]
        assert sdk_name in session.residual()
        socket_path = session.run / "vendor-sdk.sock"
        assert socket_path.is_socket()
        docker("kill", sdk_name)

        def failure():
            state, _ = request(session.client, BASE, "/api/state")
            fault = state["simulation"]["fault"]
            if (
                fault
                and not state["control"]["ready"]
                and (session.run / "sdk-exit.json").exists()
            ):
                data, headers = request(session.client, BASE, "/api/frame.jpg")
                if (
                    data.startswith(b"\xff\xd8")
                    and headers["X-Frame-Id"] != frame_before
                ):
                    return {
                        "fault": fault,
                        "image_bytes": len(data),
                        "frame": headers["X-Frame-Id"],
                    }

        info = until(failure, timeout=12)
        assert socket_path.is_socket(), "The SDK kill must leave the stale socket before teardown"
        stopped = session.shutdown()
        assert stopped["exit"] == 0 and not stopped["containers_left"] and not stopped["ports_left"], stopped
        assert not os.path.lexists(socket_path), "Native teardown left the crashed SDK socket"
    finally:
        session.cleanup()
    next_session = Probe("after-sdk-exit")
    try:
        restored = next_session.ready()
        preserved = bool(SAVED and next_session.snapshot_hash(SAVED[0]) == SAVED[1])
        assert SAVED is None or preserved
        stopped = next_session.shutdown()
        assert not stopped["containers_left"] and not stopped["ports_left"], stopped
        return {
            "failure_observed": info,
            "crashed_sdk_socket_removed": True,
            "restart_ready_s": restored["ready_s"],
            "capture_preserved": preserved,
        }
    finally:
        next_session.cleanup()


def term():
    session = Probe("sigterm")
    try:
        session.ready()
        stopped = session.shutdown(signal.SIGTERM)
        return {
            "run": str(session.run.relative_to(REPO)),
            **stopped,
            "passed": not stopped["containers_left"] and not stopped["ports_left"],
        }
    finally:
        session.cleanup()
        until(lambda: not any(map(port_live, PORTS)), timeout=7)


def bad_admin():
    with socket.socket() as occupied:
        occupied.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        occupied.bind(("127.0.0.1", PORTS[-1]))
        occupied.listen()
        attempt = Probe("occupied-admin", occupied_admin=True)
        try:
            exit_code = attempt.proc.wait(timeout=39)
            log = attempt.log_path.read_text()
            assert exit_code != 0 and "Address already in use" in log, log[-1000:]
            residual = attempt.residual()
            assert not residual and not any(map(port_live, PORTS[:2])), residual
            return {
                "exit": exit_code,
                "containers_left": residual,
                "operator_port_left": port_live(PORTS[0]),
            }
        finally:
            attempt.cleanup()


def duplicate_store():
    session = Probe("store-lock")
    try:
        session.ready()
        args = session.args.copy()
        for option, port in (
            ("--app-port", 18191),
            ("--relay-port", 18193),
            ("--admin-port", 18194),
        ):
            args[args.index(option) + 1] = str(port)
        for port in (18191, 18193, 18194):
            assert not port_live(port), (
                f"Duplicate-store probe port already in use: {port}"
            )
        attempt = subprocess.run(
            args, cwd=REPO, env=ENV, capture_output=True, text=True, timeout=35
        )
        (ROOT / "duplicate-store.log").write_text(attempt.stdout + attempt.stderr)
        assert (
            attempt.returncode
            and "Another managed Gazebo app owns this evidence store" in attempt.stderr
        )
        assert session.status_ready()
        stopped = session.shutdown()
        assert not stopped["containers_left"] and not stopped["ports_left"], stopped
        return {
            "second_launcher_exit": attempt.returncode,
            "first_session_remained_ready": True,
        }
    finally:
        session.cleanup()


def killed_launcher(*, startup=False):
    session = Probe("sigkill-startup" if startup else "sigkill")
    try:
        if startup:

            def sdk_starting():
                run = session.resolve_run()
                if run and run_names(run)[1] in session.residual():
                    return not (run / "pairing-code.txt").is_file()

            until(sdk_starting, timeout=18)
            observed = {"stage": "SDK container created before console startup"}
        else:
            observed = session.ready()
        stopped = session.shutdown(signal.SIGKILL)
        assert stopped["exit"] == -signal.SIGKILL
        return {
            "run": str(session.run.relative_to(REPO)),
            **observed,
            **stopped,
            "passed": session.released(),
        }
    finally:
        session.cleanup()
        until(lambda: not any(map(port_live, PORTS)), timeout=8)


def switch_while_in_use():
    first = Probe("switch-a", store=ROOT / "switch-a")
    active = ROOT / "switch-active.json"
    try:
        origin_a = first.ready()["frame_id"].split(":")[0]
        capture_a = browser(first, "capture", label="switch-a-capture")
        hash_a = first.snapshot_hash(capture_a["id"])
        with (
            (ROOT / "switch-interrupt.log").open("w") as log,
            subprocess.Popen(
                browser_command(first, "interrupt", "switch-interrupt", active),
                cwd=REPO,
                stdout=log,
                stderr=subprocess.STDOUT,
            ) as client,
        ):
            try:
                until(active.is_file, timeout=20)
                usage = json.loads(active.read_text())
                assert usage["vx_cm_s"] == 16
                stopped = first.shutdown(signal.SIGKILL)
                assert stopped["exit"] == -signal.SIGKILL and first.released(), stopped
                assert client.wait(timeout=20) == 0, (
                    "Browser did not observe controls locked on disconnect"
                )
            finally:
                if client.poll() is None:
                    client.terminate()
                    client.wait(timeout=8)
    finally:
        first.cleanup()

    second = Probe("switch-b", store=ROOT / "switch-b", scene="diagnostic_room_v1")
    try:
        origin_b = second.ready()["frame_id"].split(":")[0]
        assert origin_b != origin_a
        initial_b, _ = request(second.client, BASE, "/api/recordings")
        assert initial_b["active_id"] is None and not initial_b["sessions"]
        capture_b = browser(second, "capture", label="switch-b-capture")
        b_drive = browser(
            second, "drive-and-replay", capture_b["id"], label="switch-b-drive",
            snapshot_digest=second.snapshot_hash(capture_b["id"]),
        )
        assert second.shutdown()["exit"] == 0 and second.released()
    finally:
        second.cleanup()

    returned = Probe("switch-a-return", store=first.store)
    try:
        origin_a_new = returned.ready()["frame_id"].split(":")[0]
        assert origin_a_new not in {origin_a, origin_b}
        overview, _ = request(returned.client, BASE, "/api/recordings")
        assert overview["active_id"] is None
        assert {row["id"] for row in overview["sessions"]} == {
            capture_a["id"],
            usage["id"],
        }
        recording, _ = request(returned.client, BASE, f"/api/recordings/{usage['id']}")
        assert (
            recording["status"] == "completed"
            and recording["reason"] == "host_shutdown"
        )
        assert recording["samples"], "Interrupted recording must retain its samples"
        assert returned.snapshot_hash(capture_a["id"]) == hash_a
        a_drive = browser(
            returned, "drive-and-replay", capture_a["id"], label="switch-a-return", snapshot_digest=hash_a,
        )
        assert returned.shutdown()["exit"] == 0 and returned.released()
        return {
            "kill_cleanup_s": stopped["stop_s"],
            "active_before_kill": usage,
            "switch_b": b_drive,
            "switch_a_return": a_drive,
            "a_recording_status": recording["status"],
            "a_recording_reason": recording["reason"],
            "a_recorded_samples": len(recording["samples"]),
            "a_original_capture_preserved": True,
        }
    finally:
        returned.cleanup()


def terminate(signum, frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description="Run hosted Scout lifecycle scenarios.")
    parser.add_argument("--sdk-loss-only", action="store_true", help="Capture, then kill and recover the original SDK.")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, terminate)
    assert not any(map(port_live, PORTS)), "Lifecycle probe ports must be free"
    subprocess.run(
        ["make", "app-build", f"APP_BUILD_DIR={ROOT / 'client'}"], cwd=REPO, check=True
    )
    subprocess.run(
        [
            "npm",
            "--prefix",
            "web",
            "run",
            "build",
            "--",
            "--config",
            "vite.admin.config.ts",
            "--outDir",
            str(ROOT / "admin"),
        ],
        cwd=REPO,
        check=True,
    )
    try:
        scenario(
            "Graceful SIGINT cycle 1 and browser capture",
            lambda: normal(1, mode="capture"),
        )
        if not args.sdk_loss_only:
            scenario(
                "Graceful SIGINT cycle 2 and browser Drive/Replay",
                lambda: normal(2, mode="drive-and-replay"),
            )
            scenario("Graceful SIGINT cycle 3", lambda: normal(3))
        scenario("Required SDK exits and Scout restarts", sdk_exit)
        if not args.sdk_loss_only:
            scenario("Occupied admin port startup", bad_admin)
            scenario("SIGTERM to Gazebo launcher", term)
            scenario("Concurrent start using the same evidence store", duplicate_store)
            scenario("SIGKILL to Gazebo launcher", killed_launcher)
            scenario("SIGKILL during SDK startup", lambda: killed_launcher(startup=True))
            scenario("Switch A to B and back after SIGKILL during use", switch_while_in_use)
    finally:
        remaining = {
            str(item.resolve_run()): item.residual()
            for item in SESSIONS
            if item.residual()
        }
        sdk_sockets = []
        for item in SESSIONS:
            run = item.resolve_run()
            if run is not None and os.path.lexists(run / "vendor-sdk.sock"):
                sdk_sockets.append(str(run / "vendor-sdk.sock"))
        ports = [port for port in PORTS if port_live(port)]
        leftovers = {
            "final_owned_containers": remaining,
            "final_owned_ports": ports,
            "final_owned_sdk_sockets": sdk_sockets,
        }
        print(json.dumps(leftovers), flush=True)
        (ROOT / "scout-results.json").write_text(
            json.dumps(
                {
                    "scenarios": RESULTS,
                    **leftovers,
                    "preserved_snapshot": SAVED,
                },
                indent=2,
            )
            + "\n"
        )
    return any(leftovers.values()) or not all(row["passed"] for row in RESULTS)


if __name__ == "__main__":
    raise SystemExit(main())
