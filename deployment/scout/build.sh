#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$root"
image="${1:-scout-console:local}"
context="$(mktemp -d)"
trap 'rm -rf -- "$context"' EXIT

mkdir -p "$context/scripts" "$context/deployment/simulation"
cp -- pyproject.toml uv.lock README.md "$context/"
cp -- scripts/gazebo_session.py "$context/scripts/"
cp -- deployment/simulation/operator_host.py "$context/deployment/simulation/"
rsync -a --exclude=__pycache__ --exclude=static teach_and_find/ "$context/teach_and_find/"
npm --prefix web run build -- --outDir "$context/operator-static"
npm --prefix web run build -- --config vite.admin.config.ts --outDir "$context/admin-static"
docker build --label io.puppypi.owner=embodied-scout --tag "$image" \
    --file deployment/scout/Dockerfile "$context"
