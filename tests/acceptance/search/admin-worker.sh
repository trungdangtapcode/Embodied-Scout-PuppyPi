#!/usr/bin/env bash
set -euo pipefail
umask 077
launcher_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd -- "$(git -C "$launcher_dir" rev-parse --show-toplevel)"
owned_worker=false
if [[ "${1:-}" == --owned-worker ]]; then
    owned_worker=true
    shift
fi
fixture="${1:?Supply a completed frozen Search case directory.}"
source "$launcher_dir/../common/calibrated-host.sh"
app_port="${SCOUT_SEARCH_TEST_OPERATOR_PORT:-19076}"
admin_port="${SCOUT_SEARCH_TEST_ADMIN_PORT:-19077}"

prepare_calibrated_host search-admin "$launcher_dir/admin-worker.sh" "$owned_worker"
start_calibrated_host .venv-dev/bin/python scripts/experiments/search/server.py --output "$output/evaluation-truth.json"
record_calibrated_fingerprints scripts/experiments/search/server.py
export SCOUT_SEARCH_TEST_HOST_PID="$host"
node tests/acceptance/search/admin-worker.mjs \
    "$operator_url" "$admin_url" "$output" "$fixture/references"
stop_calibrated_host

.venv-dev/bin/python - "$output" <<'PY'
import json
from pathlib import Path
import sys

output = Path(sys.argv[1])
report = json.loads((output / "admin-search.json").read_text())
trace = json.loads((output / "evaluation-truth.json").read_text())
stop = report["stages"][0]
start_time = stop["before"]["host_monotonic_ns"] / 1e9
zero_time = stop["stopStart"]["host_monotonic_ns"] / 1e9
end_time = stop["stopEnd"]["host_monotonic_ns"] / 1e9
trajectory = trace["trajectory"]
before_zero = [item for item in trajectory if start_time <= item["at"] < zero_time]
assert any(any(item["command"]) for item in before_zero), "The renderer never received motion."
assert before_zero[-1]["command"] == [0, 0], "The renderer did not receive zero."
watch = [item for item in trajectory if zero_time <= item["at"] <= end_time]
assert all(item["command"] == [0, 0] for item in watch), "Renderer received later motion."
pose_by_frame = {frame["frame_id"]: frame["pose"] for frame in trace["frames"]}
poses = [pose_by_frame[frame] for frame in set(stop["cameraFrames"])]
assert len(poses) > 3 and all(pose == poses[0] for pose in poses), "The observed camera pose moved after Stop."
(output / "renderer-stop-check.json").write_text(json.dumps({
    "command_samples_before_zero": len(before_zero),
    "nonzero_samples_before_zero": sum(any(item["command"]) for item in before_zero),
    "command_samples_after_zero": len(watch),
    "stationary_frame_samples": len(poses),
    "observed_seconds": end_time - zero_time,
}, indent=2) + "\n")
PY
