"""Check local inline Markdown link targets in project documentation."""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"!?\[[^\]\n]*\]\(([^)\n]+)\)")


def ignored_targets(root: Path, targets: set[str]) -> set[str]:
    """Catch working links that disappear in a clone. Archives have no index."""
    if not targets or not (root / ".git").exists():
        return set()
    top = subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"], cwd=root, text=True,
    ).strip()
    if Path(top).resolve() != root.resolve():
        raise RuntimeError(f"Unexpected repository root for {root}")
    result = subprocess.run(
        ["git", "check-ignore", "--stdin", "-z"], cwd=root,
        input="".join(f"{p}\0" for p in sorted(targets)), capture_output=True, text=True,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr.strip())
    return set(result.stdout.split("\0")) - {""}


def main() -> int:
    documents = sorted(ROOT.glob("*.md"))
    for folder in ("docs", "assets", "outputs", "tests/acceptance"):
        documents.extend(sorted((ROOT / folder).rglob("*.md")))
    errors: list[str] = []
    links: dict[str, set[Path]] = {}
    count = 0
    for document in documents:
        # Exclude examples in fenced code, including proposed manifest content.
        body = re.sub(r"```.*?```", "", document.read_text(encoding="utf-8"),
                      flags=re.DOTALL)
        for match in LINK.finditer(body):
            target = match.group(1).strip()
            target = target[1:target.index(">")] if target.startswith("<") else target.split()[0]
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            count += 1
            destination = document.parent / unquote(parsed.path)
            if not destination.exists():
                errors.append(f"{document.relative_to(ROOT)}: missing {target}")
            elif destination.resolve().is_relative_to(ROOT):
                relative = destination.resolve().relative_to(ROOT).as_posix()
                links.setdefault(relative, set()).add(document.relative_to(ROOT))
    for path in sorted(ignored_targets(ROOT, set(links))):
        for document in sorted(links[path]):
            errors.append(f"{document}: ignored by Git: {path}. Link a reviewed export instead.")
    for error in errors:
        print(error)
    if not errors:
        print(f"Validated {count} local link targets in {len(documents)} documents.")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
