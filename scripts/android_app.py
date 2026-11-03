#!/usr/bin/env python3
"""Build the real Capacitor Android launcher; SDK/build outputs stay local."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MOBILE = ROOT / "mobile"
CLI_VERSION = "19.0"
CLI_URL = "https://dl.google.com/android/repository/commandlinetools-linux-13114758_latest.zip"
# SHA-1 published by Google repository2-1.xml; SHA-256 of that verified archive.
CLI_SHA1 = "5fdcc763663eefb86a5b8879697aa6088b041e70"
CLI_SHA256 = "7ec965280a073311c339e571cd5de778b9975026cfcbe79f2b1cdcb1e15317ee"
PACKAGES = ("platform-tools", "platforms;android-36", "build-tools;36.0.0")
JDK_HOME = ROOT / ".toolchains/jdk-21.0.13+9"
JDK_URL = "https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13%2B9/OpenJDK21U-jdk_x64_linux_hotspot_21.0.13_9.tar.gz"
JDK_SHA256 = "d7f5d5cf865a2902b70ff549b97586a7d3f234e016f041ab447ea740c7d66d1c"
SIGNING = ("SCOUT_KEYSTORE", "SCOUT_STORE_PASSWORD", "SCOUT_KEY_ALIAS", "SCOUT_KEY_PASSWORD")


def run(args: list[str], env: dict[str, str], *, cwd: Path = ROOT, **kwargs):
    return subprocess.run(args, cwd=cwd, env=env, check=True, **kwargs)


def output(args: list[str], env: dict[str, str]) -> str:
    return run(args, env, capture_output=True, text=True).stdout.strip()


def environment() -> tuple[dict[str, str], Path]:
    env = os.environ.copy()
    sdk = Path(env.get("PUPPYPI_ANDROID_SDK") or env.get("ANDROID_HOME")
               or env.get("ANDROID_SDK_ROOT") or ROOT / ".toolchains/android-sdk").resolve()
    env["ANDROID_HOME"] = env["ANDROID_SDK_ROOT"] = str(sdk)
    env["GRADLE_USER_HOME"] = str(ROOT / ".toolchains/gradle")
    if not env.get("JAVA_HOME") and JDK_HOME.is_dir():
        env["JAVA_HOME"] = str(JDK_HOME)
    if env.get("JAVA_HOME"):
        env["PATH"] = str(Path(env["JAVA_HOME"]) / "bin") + os.pathsep + env["PATH"]
    return env, sdk


def preflight(env: dict[str, str]) -> dict[str, str]:
    for name in ("java", "javac", "node", "npm"):
        if not shutil.which(name, path=env["PATH"]):
            raise RuntimeError(f"Missing {name}. Install JDK 21 and Node.js >=22.12 first.")
    java = run(["java", "-version"], env, capture_output=True, text=True).stderr
    version = re.search(r'version "(\d+)', java)
    if not version or int(version[1]) != 21:
        raise RuntimeError("This build is pinned to JDK 21. Set JAVA_HOME to that JDK.")
    if not output(["javac", "-version"], env).startswith("javac 21."):
        raise RuntimeError("The selected javac must also be JDK 21.")
    node = output(["node", "--version"], env)
    node_parts = [int(part) for part in node.lstrip("v").split(".")[:2]]
    if node_parts < [22, 12]:
        raise RuntimeError("Capacitor 8 requires Node.js >=22.12.")
    return {"java": java.strip(), "node": node, "npm": output(["npm", "--version"], env)}


def setup_jdk() -> None:
    if JDK_HOME.is_dir():
        return
    JDK_HOME.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="scout-jdk-", dir=JDK_HOME.parent) as temporary:
        archive = Path(temporary) / "jdk.tar.gz"
        print("Downloading pinned Temurin JDK 21.0.13+9", flush=True)
        with urllib.request.urlopen(JDK_URL, timeout=120) as response, archive.open("wb") as stream:
            shutil.copyfileobj(response, stream)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != JDK_SHA256:
            raise RuntimeError("JDK archive checksum mismatch.")
        with tarfile.open(archive) as bundle:
            bundle.extractall(temporary, filter="data")
        shutil.move(str(Path(temporary) / JDK_HOME.name), JDK_HOME)


def setup(env: dict[str, str], sdk: Path, accept: bool) -> None:
    if not accept:
        raise RuntimeError("SDK setup requires --accept-licenses to accept Google's Android SDK terms.")
    manager = sdk / f"cmdline-tools/{CLI_VERSION}/bin/sdkmanager"
    if not manager.exists():
        sdk.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="scout-sdk-", dir=sdk) as temporary:
            archive = Path(temporary) / "tools.zip"
            print(f"Downloading pinned Android command-line tools {CLI_VERSION}", flush=True)
            with urllib.request.urlopen(CLI_URL, timeout=120) as response, archive.open("wb") as stream:
                shutil.copyfileobj(response, stream)
            if hashlib.sha256(archive.read_bytes()).hexdigest() != CLI_SHA256:
                raise RuntimeError("Android SDK archive checksum mismatch; refusing extraction.")
            target = sdk / f"cmdline-tools/{CLI_VERSION}"
            target.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(archive) as bundle:
                for member in bundle.infolist():
                    relative = Path(member.filename).relative_to("cmdline-tools")
                    destination = (target / relative).resolve()
                    if not destination.is_relative_to(target.resolve()):
                        raise RuntimeError("Unsafe SDK archive path.")
                    if member.is_dir():
                        destination.mkdir(parents=True, exist_ok=True)
                    else:
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        destination.write_bytes(bundle.read(member))
                        destination.chmod((member.external_attr >> 16) & 0o777)
    run([str(manager), f"--sdk_root={sdk}", "--licenses"], env,
        input="y\n" * 1000, text=True)
    run([str(manager), f"--sdk_root={sdk}", *PACKAGES], env)
    run(["npm", "ci", "--no-audit", "--no-fund"], env, cwd=MOBILE)


def source_snapshot(env: dict[str, str]) -> dict[str, str]:
    paths = output(["git", "ls-files", "--cached", "--others", "--exclude-standard",
                    "mobile", "scripts/android_app.py", "Makefile"], env).splitlines()
    return {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                     for name in paths if (ROOT / name).is_file()}


def build(env: dict[str, str], sdk: Path, variant: str, versions: dict[str, str]) -> Path:
    for required in ("platforms/android-36/android.jar", "build-tools/36.0.0/apksigner",
                     "build-tools/36.0.0/aapt"):
        if not (sdk / required).is_file():
            raise RuntimeError(f"Missing SDK component: {required}. Run make apk-setup first.")
    if variant == "release":
        missing = [name for name in SIGNING if not env.get(name)]
        if missing:
            raise RuntimeError("Release signing requires: " + ", ".join(missing))
        key = Path(env["SCOUT_KEYSTORE"]).expanduser().resolve()
        if not key.is_file():
            raise RuntimeError("SCOUT_KEYSTORE does not point to an existing keystore.")
        env["SCOUT_KEYSTORE"] = str(key)
    run(["npm", "ci", "--no-audit", "--no-fund"], env, cwd=MOBILE)
    run(["npm", "run", "build"], env, cwd=MOBILE)
    run(["npx", "--no-install", "cap", "sync", "android"], env, cwd=MOBILE)
    source_hashes = source_snapshot(env)
    task = variant.capitalize()
    run([str(MOBILE / "android/gradlew"), "--no-daemon", "--max-workers=2",
         f":app:test{task}UnitTest", f":app:assemble{task}"], env, cwd=MOBILE / "android")
    source = MOBILE / f"android/app/build/outputs/apk/{variant}/app-{variant}.apk"
    signer = output([str(sdk / "build-tools/36.0.0/apksigner"), "verify", "--verbose",
                     "--print-certs", str(source)], env)
    badging = output([str(sdk / "build-tools/36.0.0/aapt"), "dump", "badging", str(source)], env)
    if source_snapshot(env) != source_hashes:
        raise RuntimeError("Build sources changed during assembly; rebuild before publishing this APK.")
    destination = ROOT / f"dist/android/embodied-scout-{variant}.apk"
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    destination.with_suffix(".apk.sha256").write_text(f"{digest}  {destination.name}\n")
    sdk_revisions = {str(path.relative_to(sdk)): path.read_text()
                     for path in [sdk / "platform-tools/source.properties",
                                  sdk / "platforms/android-36/source.properties",
                                  sdk / "build-tools/36.0.0/source.properties"] if path.exists()}
    manifest = {
        "apk": destination.name, "sha256": digest, "bytes": destination.stat().st_size,
        "variant": variant, "git_revision": output(["git", "rev-parse", "HEAD"], env),
        "git_dirty": bool(output(["git", "status", "--porcelain"], env)),
        "toolchain": versions, "sdk": str(sdk), "sdk_packages": list(PACKAGES),
        "sdk_revisions": sdk_revisions, "source_sha256": source_hashes,
        "signer_verification": signer, "badging": badging,
        "device_execution": "Not established by this build command.",
    }
    destination.with_suffix(".build.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"\nAPK: {destination}\nSHA-256: {digest}")
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("doctor", "setup", "build", "install"))
    parser.add_argument("--accept-licenses", action="store_true")
    parser.add_argument("--variant", choices=("debug", "release"), default="debug")
    parser.add_argument("--serial", help="Explicit adb device/emulator serial for install")
    args = parser.parse_args()
    if args.command == "setup":
        if not args.accept_licenses:
            raise RuntimeError("Setup requires --accept-licenses for the Android SDK.")
        setup_jdk()
    env, sdk = environment()
    versions = preflight(env)
    if args.command == "doctor":
        print(json.dumps({**versions, "sdk": str(sdk),
                          "installed": {p: (sdk / p.replace(";", "/")).exists()
                                        for p in PACKAGES}}, indent=2))
    elif args.command == "setup":
        setup(env, sdk, args.accept_licenses)
    elif args.command == "build":
        build(env, sdk, args.variant, versions)
    else:
        if not args.serial:
            raise RuntimeError("Install requires --serial; no device is selected automatically.")
        apk = ROOT / f"dist/android/embodied-scout-{args.variant}.apk"
        if not apk.is_file():
            raise RuntimeError("Build the APK before installing it.")
        run([str(sdk / "platform-tools/adb"), "-s", args.serial, "install", "-r", str(apk)], env)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from None
