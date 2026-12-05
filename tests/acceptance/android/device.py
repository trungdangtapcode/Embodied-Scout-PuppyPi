"""Select and verify the Android device used by the hosted APK journey."""

import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess


PACKAGE = "io.embodiedscout.puppypi"
REQUIRED_ENVIRONMENT = ("SCOUT_ANDROID_ADB", "SCOUT_ANDROID_SERIAL", "SCOUT_ANDROID_APK")


class AndroidDevice:
    def __init__(self, adb, serial, *, environment=None):
        self.command = [adb, "-s", serial]
        self.environment = environment

    def call(self, *arguments, timeout=35, stderr=None):
        return subprocess.check_output(
            [*self.command, *arguments], timeout=timeout, stderr=stderr, env=self.environment,
        )

    def property(self, key, *, timeout=10):
        return self.call("shell", "getprop", key, timeout=timeout, stderr=subprocess.DEVNULL).decode().strip()

    def webview_info(self):
        return self.call(
            "shell", "dumpsys", "webviewupdate", timeout=15, stderr=subprocess.DEVNULL,
        ).decode()

    def readiness_error(self):
        try:
            state = self.call("get-state", timeout=10, stderr=subprocess.STDOUT).decode().strip()
        except subprocess.CalledProcessError as error:
            if b"device offline" in error.output:
                return "The selected Android device is offline."
            if b"device unauthorized" in error.output:
                return "The selected Android device has not authorized ADB."
            if b"not found" in error.output:
                return "The selected Android device is not connected."
            return "ADB could not query the selected Android device."
        except (OSError, subprocess.TimeoutExpired):
            return "The selected Android device did not respond to ADB."
        if state != "device":
            return "The selected ADB target is not available as an Android device."
        try:
            if self.property("sys.boot_completed") != "1":
                return "The selected Android device has not completed boot."
            for service in ("package", "activity"):
                status = self.call(
                    "shell", "service", "check", service, timeout=10, stderr=subprocess.DEVNULL,
                ).decode().strip()
                if status != f"Service {service}: found":
                    return f"The selected Android device did not register its {service} service."
            active_webview = r"(?m)^\s*Current WebView package \(name, version\): \(\S+, \S+\)\s*$"
            if not re.search(active_webview, self.webview_info()):
                return "The selected Android device has no active WebView package."
        except (OSError, subprocess.SubprocessError):
            return "The selected Android device did not respond to ADB."
        return None

    def installed_apk_sha256(self):
        package = self.call("shell", "pm", "path", PACKAGE).decode().strip()
        if not re.fullmatch(r"package:/data/app/[a-zA-Z0-9._~=/-]+/base\.apk", package):
            raise RuntimeError("Cannot identify the installed standalone Scout APK.")
        apk = self.call("exec-out", "cat", package.removeprefix("package:"), timeout=90)
        return hashlib.sha256(apk).hexdigest()

    def installed_package_version(self):
        details = self.call("shell", "dumpsys", "package", PACKAGE).decode()
        version_code = re.search(r"(?m)^\s*versionCode=(\d+)(?:\s|$)", details)
        version_name = re.search(r"(?m)^\s*versionName=(\S+)$", details)
        if version_code is None or version_name is None:
            raise RuntimeError("Android did not report the installed Scout package version.")
        return {"code": int(version_code.group(1)), "name": version_name.group(1)}


def device_blocker(environment):
    missing = [name for name in REQUIRED_ENVIRONMENT if not environment.get(name)]
    if missing:
        return "A booted disposable Android device and signed APK are required. Set " + ", ".join(missing) + "."
    adb, serial, apk = (environment[name] for name in REQUIRED_ENVIRONMENT)
    if shutil.which(adb, path=environment.get("PATH")) is None:
        return "The selected ADB executable could not be found."
    if not Path(apk).is_file():
        return "The selected Scout APK could not be found."
    target = AndroidDevice(adb, serial, environment=environment)
    return target.readiness_error()


if __name__ == "__main__":
    if reason := device_blocker(os.environ):
        raise SystemExit(reason)
