"""Walk the signed Scout APK on an explicitly selected disposable Android device."""

import argparse
from contextlib import suppress
import hashlib
import json
from pathlib import Path
import re
from shlex import quote
import subprocess
import time
from uuid import uuid4
from xml.etree import ElementTree

from device import AndroidDevice, PACKAGE
from evidence import PNG_SIGNATURE


class ScoutAndroidUi(AndroidDevice):
    def __init__(self, adb, serial, output):
        super().__init__(adb, serial)
        self.output = output
        self.screenshots = {}
        self.dump_path = "/data/local/tmp/scout-acceptance-" + uuid4().hex + ".xml"

    def tree(self, deadline):
        target = quote(self.dump_path)
        self.call(
            "shell", f"rm -f {target} && uiautomator dump {target}",
            timeout=max(0, min(35, deadline - time.monotonic())), stderr=subprocess.DEVNULL,
        )
        data = self.call(
            "exec-out", "cat", self.dump_path,
            timeout=max(0, min(35, deadline - time.monotonic())), stderr=subprocess.DEVNULL,
        )
        return ElementTree.fromstring(data)

    def find(self, name, *, prefix=False, attributes=("text", "content-desc")):
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            try:
                tree = self.tree(deadline)
            except (
                subprocess.CalledProcessError,
                subprocess.TimeoutExpired,
                ElementTree.ParseError,
            ):
                tree = None
            for node in tree.iter("node") if tree is not None else ():
                if node.attrib.get("package") != PACKAGE:
                    continue
                values = [node.attrib.get(attribute, "") for attribute in attributes]
                if any(
                    value.startswith(name) if prefix else value == name
                    for value in values
                ):
                    return node
            time.sleep(max(0, min(0.5, deadline - time.monotonic())))
        raise RuntimeError(
            f"Android never exposed {name!r} in Scout's accessibility tree."
        )

    def tap(self, name, **query):
        node = self.find(name, **query)
        x1, y1, x2, y2 = map(int, re.findall(r"\d+", node.attrib["bounds"]))
        if x1 == x2 or y1 == y2 or node.attrib.get("enabled") != "true":
            raise RuntimeError(
                f"Cannot tap an inactive or hidden Android element: {name}."
            )
        self.call("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
        return node

    def key(self, *values):
        self.call("shell", "input", "keyevent", *values)

    def type(self, value):
        try:
            self.call("shell", "input", "text", quote(value))
        except subprocess.SubprocessError:
            # ADB includes the original argument in subprocess errors.
            raise RuntimeError("Android did not accept the text input.") from None

    def fill_edit_text(self, value):
        node = self.tap("android.widget.EditText", attributes=("class",))
        if previous := node.attrib.get("text"):
            self.key("KEYCODE_MOVE_END", *("KEYCODE_DEL" for _ in previous))
        self.type(value)

    def dismiss_keyboard(self):
        if b"mInputShown=true" in self.call("shell", "dumpsys", "input_method"):
            self.key("KEYCODE_BACK")

    def screenshot(self, name):
        data = self.call("exec-out", "screencap", "-p")
        if not data.startswith(PNG_SIGNATURE):
            raise RuntimeError("Android did not return a PNG screenshot.")
        filename = f"{name}.png"
        (self.output / filename).write_bytes(data)
        self.screenshots[filename] = hashlib.sha256(data).hexdigest()

    def remove_ui_dump(self):
        self.call("shell", "rm", "-f", self.dump_path, timeout=5, stderr=subprocess.DEVNULL)

    def visible_messages(self, secret):
        tree = self.tree(time.monotonic() + 12)
        messages = []
        for node in tree.iter("node"):
            fields = node.attrib
            if (fields.get("package") != PACKAGE or fields.get("password") == "true"
                    or fields.get("class", "").endswith("EditText")):
                continue
            value = fields.get("text") or fields.get("content-desc")
            if value:
                messages.append(value.replace(secret, "[redacted]")[:200])
        return list(dict.fromkeys(messages))[:24]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", required=True)
    parser.add_argument("--serial", required=True)
    parser.add_argument("--apk", type=Path, required=True)
    parser.add_argument("--use-installed-apk", action="store_true")
    parser.add_argument("--server", required=True)
    parser.add_argument("--pairing-code-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"https?://[a-zA-Z0-9.:\[\]_-]+", args.server):
        parser.error("Use the disposable host's root URL with no trailing slash.")
    args.output.mkdir(parents=True, exist_ok=False)
    android = ScoutAndroidUi(args.adb, args.serial, args.output)
    code = args.pairing_code_file.read_text().strip()
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,256}", code):
        parser.error("This test requires the disposable host's URL-safe pairing code.")
    result = {
        "apk_sha256": hashlib.sha256(args.apk.read_bytes()).hexdigest(),
        "server_origin": args.server,
        "screenshots": android.screenshots,
        "stages": [],
    }
    step = "verify Android readiness before installing Scout"
    try:
        if reason := android.readiness_error():
            raise RuntimeError(reason)
        step = "install and open Scout"
        result["android_api"] = android.property("ro.build.version.sdk")
        result["android_build_fingerprint"] = android.property("ro.build.fingerprint")
        result["android_emulator"] = android.property("ro.kernel.qemu") == "1"
        result["webview"] = android.webview_info()
        if args.use_installed_apk:
            result["install"] = "Using the previously installed standalone APK"
        else:
            result["install"] = (
                android.call("install", "-r", str(args.apk), timeout=90, stderr=subprocess.STDOUT)
                .decode()
                .strip()
            )
        result["installed_apk_sha256"] = android.installed_apk_sha256()
        if result["installed_apk_sha256"] != result["apk_sha256"]:
            raise RuntimeError("The installed Scout APK hash differs from the build under test.")
        result["installed_package_version"] = android.installed_package_version()
        android.call(
            "shell", "am", "start", "-W", "-n", f"{PACKAGE}/.MainActivity", timeout=75
        )
        android.find("Connect to PuppyPi")
        android.screenshot("01-launcher")
        result["stages"].append(step)

        step = "reject an invalid server URL"
        invalid = args.server + "/api"
        android.fill_edit_text(invalid)
        android.dismiss_keyboard()
        android.tap("Connect")
        android.find("Enter a root HTTPS URL", prefix=True)
        android.screenshot("02-invalid-origin")
        result["stages"].append(step)

        step = "pair with the hosted Scout console"
        android.fill_edit_text(args.server)
        android.dismiss_keyboard()
        android.tap("Connect")
        android.find("Pairing code")
        android.fill_edit_text(code)
        android.dismiss_keyboard()
        android.tap("Open Field Console")
        android.find("Robot camera view")
        android.find("Front view")
        android.find("Gazebo RGB · Hiwonder joystick autogait / QEMU")
        android.screenshot("03-hosted-camera")
        result["stages"].append(step)

        step = "dismiss a dialog and leave Observe through native Back"
        android.tap("Observe")
        android.tap("Compare objects")
        android.find("Reference objects supplied to the model")
        android.tap("Console settings")
        android.find("Language")
        android.screenshot("04-settings-over-observe")
        android.key("KEYCODE_BACK")
        android.find("Reference objects supplied to the model")
        android.screenshot("05-dialog-dismissed")
        android.key("KEYCODE_BACK")
        android.find("Register object")
        android.key("KEYCODE_BACK")
        android.find("Arm controls")
        result["stages"].append(step)

        step = "return to Connection and reopen the stored origin"
        android.key("KEYCODE_BACK")
        android.find("Connect to PuppyPi")
        android.find(args.server)
        android.screenshot("06-connection-return")
        android.call("shell", "am", "force-stop", PACKAGE)
        android.call("shell", "am", "start", "-W", "-n", f"{PACKAGE}/.MainActivity", timeout=75)
        android.find(args.server)
        android.tap("Connect")
        android.find("Arm controls")
        android.find("Front view")
        android.screenshot("07-reopened-paired-console")
        result["stages"].append(step)
    except Exception as error:
        detail = str(error)
        if step == "install and open Scout" and isinstance(error, subprocess.CalledProcessError) and error.output:
            detail += "\n" + error.output.decode(errors="replace").strip()
        result["failure"] = {
            "step": step,
            "type": type(error).__name__,
            "detail": detail.replace(code, "[redacted]")[:1000],
        }
        with suppress(OSError, subprocess.SubprocessError, ElementTree.ParseError):
            result["failure"]["visible_messages"] = android.visible_messages(code)
        if step != "pair with the hosted Scout console":
            with suppress(OSError, subprocess.SubprocessError, RuntimeError):
                android.screenshot("failure")
        raise
    finally:
        try:
            android.remove_ui_dump()
        except (OSError, subprocess.SubprocessError):
            result["ui_dump_removed"] = False
        else:
            result["ui_dump_removed"] = True
        (args.output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    if not result["ui_dump_removed"]:
        raise RuntimeError("Android did not remove the acceptance UI dump.")


if __name__ == "__main__":
    main()
