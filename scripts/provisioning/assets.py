"""Install only the configured upstream revisions and checkpoint bytes."""

from pathlib import Path
import subprocess
import tempfile


def run(*args):
    subprocess.run(list(args), check=True)


def prepare_source(url, path, revision):
    from teach_and_find.model_artifacts import verified_checkout

    source = Path(path).expanduser().resolve()
    if not source.exists():
        source.parent.mkdir(parents=True, exist_ok=True)
        run("git", "clone", "--no-checkout", url, str(source))
        run("git", "-C", str(source), "checkout", revision)
    return verified_checkout(str(source), revision, "VISION_SETUP")


def prepare_checkpoint(url, path, digest):
    from teach_and_find.model_artifacts import verified_weights

    checkpoint = Path(path).expanduser().resolve()
    checkpoint.parent.mkdir(parents=True, exist_ok=True)
    if not checkpoint.exists():
        with tempfile.NamedTemporaryFile(dir=checkpoint.parent, delete=False) as tmp:
            name = Path(tmp.name)
        try:
            # Publish the selected asset only after its digest matches.
            run(
                "curl",
                "--fail",
                "--location",
                "--max-time",
                "180",
                "--connect-timeout",
                "10",
                "--output",
                str(name),
                url,
            )
            verified_weights(str(name), digest, "VISION_SETUP")
            name.replace(checkpoint)
        finally:
            name.unlink(missing_ok=True)
    verified_weights(str(checkpoint), digest, "VISION_SETUP")
