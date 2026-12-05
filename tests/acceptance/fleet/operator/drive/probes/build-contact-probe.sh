#!/usr/bin/env bash
set -euo pipefail

profile_dir=$1
build_container=$2
scope=${3:-global}
case "$scope" in
    global|obstacles|ground-plane) ;;
    *) printf 'Unknown Gazebo contact scope: %s\n' "$scope" >&2; exit 2 ;;
esac
source_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source_file="$source_dir/gazebo-contact-probe.cpp"
image="$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["services"]["gazebo"]["image"])' "$profile_dir/services.json")"
builder_user="$(id -u):$(id -g)"
if [[ "$(docker info --format '{{json .SecurityOptions}}')" == *'"name=rootless"'* ]]; then
    builder_user=0:0
fi

docker run --rm --name "$build_container" --network none --cpus 2 \
    --user "$builder_user" --entrypoint /bin/bash \
    --mount "type=bind,source=$source_file,target=/contacts.cpp,readonly" \
    --mount "type=bind,source=$source_dir/gazebo-contact-filter.cpp,target=/contact-filter.cpp,readonly" \
    --mount "type=bind,source=$profile_dir,target=/probe" \
    "$image" -ec 'pkg-config --modversion gazebo
        flags=$(pkg-config --cflags --libs gazebo)
        g++ -O1 /contacts.cpp $flags -std=c++17 -pthread -o /probe/gazebo-contact-observer
        if [[ $1 != global ]]; then
            g++ -O1 -fPIC -shared /contact-filter.cpp $flags -std=c++17 -pthread -o /probe/gazebo-contact-filter.so
        fi' build-contact "$scope"
sha256sum "$source_file" "$profile_dir/gazebo-contact-observer"

if [[ "$scope" != global ]]; then
    sha256sum "$source_dir/gazebo-contact-filter.cpp" "$profile_dir/gazebo-contact-filter.so"
    python3 - "$profile_dir" "$source_dir/../fixtures/drive-obstacles.json" "$scope" <<'PY'
import hashlib
import json
from pathlib import Path
import sys

profile_dir, fixtures = map(Path, sys.argv[1:3])
if sys.argv[3] == "obstacles":
    models = sorted({model for trial in json.loads(fixtures.read_text()) for model in trial["models"]})
else:
    models = ["ground_plane"]
plugin = profile_dir / "gazebo-contact-filter.so"
manifest = {"models": models, "plugin_sha256": hashlib.sha256(plugin.read_bytes()).hexdigest()}
(profile_dir / "contact-filter.json").write_text(json.dumps(manifest, indent=2) + "\n")
overlay = profile_dir / "services.json"
services = json.loads(overlay.read_text())
services["services"]["gazebo"]["environment"]["PUPPYPI_GAZEBO_ACCEPTANCE_CONTACT_FILTER"] = "1"
overlay.write_text(json.dumps(services, indent=2) + "\n")
PY
fi
