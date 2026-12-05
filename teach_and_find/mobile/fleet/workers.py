"""Access to the fleet's host-owned model workers by registry target."""

from dataclasses import replace
from http.client import HTTPException

from teach_and_find.errors import AssistantError
from teach_and_find.mobile.fleet.private import local_request


class FleetWorker:
    def __init__(self, directory, route, label, kind):
        self.socket = directory / "registration.sock"
        self.route, self.label, self.kind = route, label, kind

    def request(self, method, suffix="", *, timeout):
        try:
            status, body = local_request(self.socket, method, self.route + suffix, timeout=timeout)
        except (OSError, ValueError, HTTPException) as error:
            raise AssistantError(f"{self.kind}_SUPERVISOR_UNAVAILABLE",
                                 f"The host {self.label} supervisor is unavailable.") from error
        if status != 200:
            raise AssistantError(f"{self.kind}_WORKER_ACTION_REJECTED", body["detail"])
        return body

    def info(self):
        try:
            return self.request("GET", timeout=0.6)
        except AssistantError as error:
            return {
                "available": False,
                "pid": None,
                "profile": None,
                "action": None,
                "reason": str(error),
                "failure": None,
            }

    def start(self):
        self.request("POST", "/start", timeout=2)

    def stop(self):
        self.request("POST", "/stop", timeout=13)


class FleetRegistration(FleetWorker):
    def __init__(self, settings, directory, robot_id):
        super().__init__(directory, f"/robots/{robot_id}", "registration", "ENROLLMENT")
        self.settings = replace(settings, enrollment=replace(settings.enrollment, enabled=False))
        self.active_settings = replace(settings, enrollment=replace(settings.enrollment, enabled=True))

    def effective(self):
        info = self.info()
        if info["pid"] and info["profile"] and not info.get("stopping"):
            return self.active_settings, info["pid"], info["profile"]
        return self.settings, None, None
