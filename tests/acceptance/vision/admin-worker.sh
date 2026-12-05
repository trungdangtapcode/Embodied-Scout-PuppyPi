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
app_port="${SCOUT_VISION_TEST_OPERATOR_PORT:-19078}"
admin_port="${SCOUT_VISION_TEST_ADMIN_PORT:-19079}"
shutdown="${SCOUT_VISION_TEST_SHUTDOWN:-TERM}"
[[ "$shutdown" == TERM || "$shutdown" == KILL ]]

prepare_calibrated_host vision-admin "$launcher_dir/admin-worker.sh" "$owned_worker"
start_calibrated_host .venv-dev/bin/python -m teach_and_find.mobile \
    --robot search-sim --host 127.0.0.1 --data-dir "$TEACH_FIND_DATA_DIR"
record_calibrated_fingerprints teach_and_find/mobile/__main__.py
export SCOUT_VISION_TEST_HOST_PID="$host"
node tests/acceptance/vision/admin-worker.mjs \
    "$operator_url" "$admin_url" "$output" "$fixture/references"
stop_calibrated_host "$shutdown"

worker="$(jq -er '.lastWorker' "$output/admin-vision.json")"
# A killed host cannot reap the orphan. Accept only an exited kernel zombie or no process.
stopped=false
for _ in {1..60}; do
    if [[ ! -e "/proc/$worker/status" ]] || rg --quiet '^State:[[:space:]]*Z' "/proc/$worker/status"; then
        stopped=true
        break
    fi
    sleep .25
done
if ! "$stopped"; then
    printf 'Owned worker survived %s.\n' "$shutdown" >&2
    exit 1
fi

.venv-dev/bin/python - "$output" "$shutdown" <<'PY_CHECK'
import json
from pathlib import Path
import sqlite3
import sys

output = Path(sys.argv[1])
report = json.loads((output / "admin-vision.json").read_text())
database = output / "store" / "assistant.sqlite3"
with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as store:
    state = store.execute("SELECT status, error_code, result_json FROM memory_jobs WHERE id=?", (report["lastJob"],)).fetchone()
assert state == ("interrupted", "WORKER_INTERRUPTED", None), state
(output / "host-teardown.txt").write_text(
    f"Owned worker exited after {sys.argv[2]}. Its active original model job was interrupted.\n"
)
PY_CHECK

if [[ "$shutdown" == KILL ]]; then
    mv -- "$output/host.log" "$output/host-before-restart.log"
    mv -- "$output/credentials" "$output/credentials-before-restart"
    start_calibrated_host .venv-dev/bin/python -m teach_and_find.mobile \
        --robot search-sim --host 127.0.0.1 --data-dir "$TEACH_FIND_DATA_DIR"
    node tests/acceptance/vision/host-restart.mjs "$operator_url" "$admin_url" "$output"
    stop_calibrated_host TERM
fi
