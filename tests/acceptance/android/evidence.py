"""Verify the device artifacts behind the installed Android connection walk."""

from hashlib import sha256
import re


REQUIRED_SCREENSHOTS = {
    "01-launcher.png",
    "02-invalid-origin.png",
    "03-hosted-camera.png",
    "04-settings-over-observe.png",
    "05-dialog-dismissed.png",
    "06-connection-return.png",
    "07-reopened-paired-console.png",
}
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def installed_walk_error(directory, report):
    apk = report.get("apk_sha256")
    if not isinstance(apk, str) or not re.fullmatch(r"[0-9a-f]{64}", apk) or apk != report.get("installed_apk_sha256"):
        return "android_installed_apk_not_verified"
    version = report.get("installed_package_version")
    if (not isinstance(version, dict) or type(version.get("code")) is not int
            or not isinstance(version.get("name"), str) or not version["name"]):
        return "android_installed_version_missing"
    if report.get("ui_dump_removed") is not True:
        return "android_ui_dump_cleanup_unverified"
    screenshots = report.get("screenshots")
    if not isinstance(screenshots, dict) or set(screenshots) != REQUIRED_SCREENSHOTS:
        return "android_screenshots_incomplete"
    for name, digest in screenshots.items():
        path = directory / name
        if path.is_symlink():
            return f"android_screenshot_not_local:{name}"
        try:
            data = path.read_bytes()
        except OSError:
            return f"android_screenshot_unavailable:{name}"
        if not data.startswith(PNG_SIGNATURE) or sha256(data).hexdigest() != digest:
            return f"android_screenshot_changed:{name}"
    return None
