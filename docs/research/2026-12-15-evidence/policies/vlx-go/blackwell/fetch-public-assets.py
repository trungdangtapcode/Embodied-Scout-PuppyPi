from pathlib import Path
import hashlib
import subprocess

root = Path.home() / "vlx-go"
repos = {
    "vlxgo": ("omlab/VLX-Go-1.0", "c4a5b311200a0ceafb7b2061e8ae33705ab0bce7"),
    "siglip": ("google/siglip-so400m-patch14-384", "9fdffc58afc957d1a03a25b10dba0329ab15c2a3"),
}
for row in (root/"receipts/assets.sha256").read_text().splitlines():
    digest, path = row.split("  ", 1)
    _, group, filename = path.split("/", 2)
    if group not in repos:
        continue
    dest = root/path
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file():
        with dest.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() == digest:
                continue
    repo, revision = repos[group]
    partial = dest.with_name(dest.name + ".download")
    subprocess.run([
        "curl", "--fail", "--silent", "--show-error", "--location", "--retry", "2",
        "--connect-timeout", "12", "--speed-time", "30", "--speed-limit", "4096",
        "--output", str(partial), f"https://huggingface.co/{repo}/resolve/{revision}/{filename}",
    ], check=True)
    with partial.open("rb") as stream:
        assert hashlib.file_digest(stream,"sha256").hexdigest()==digest, f"Digest mismatch for {path}"
    partial.replace(dest)
    print(f"Verified {path} ({dest.stat().st_size} bytes)", flush=True)
