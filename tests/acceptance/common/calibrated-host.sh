#!/usr/bin/env bash
# Shared setup for isolated browser walks on the calibrated CPU fixture.

prepare_calibrated_host() {
    local kind="$1" script="$2" owned_worker="$3"
    [[ -s "$fixture/manifest.json" && -s "$fixture/references/enrollment.json" ]]
    [[ "$app_port" =~ ^[0-9]+$ && "$admin_port" =~ ^[0-9]+$ && "$app_port" != "$admin_port" ]]
    [[ -z "$(ss -ltnH "( sport = :$app_port or sport = :$admin_port )")" ]]
    if ! "$owned_worker"; then
        exec python3 "$(dirname -- "${BASH_SOURCE[0]}")/launcher_owner.py" "$kind" "$script" "$fixture"
    fi
    : "${SCOUT_CALIBRATED_ARTIFACTS:?Owned worker requires a private calibrated run directory}"
    output="$SCOUT_CALIBRATED_ARTIFACTS"
    if [[ "${output%/*}" != "$PWD/runs" || ! "${output##*/}" =~ ^acceptance-${kind}-[a-f0-9]+$ ||
          ! -d "$output" || -L "$output" ]]; then
        printf 'Invalid private calibrated run directory.\n' >&2
        exit 2
    fi
    host=
    trap cleanup_calibrated_host EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    trap 'exit 129' HUP

    export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=-1
    export TEACH_FIND_DATA_DIR="$output/store" PUPPYPI_APP_STATIC_DIR="$output/operator-static"
    export PUPPYPI_SEARCH_ENABLED=1 PUPPYPI_VISION_ENABLED=1 PUPPYPI_SEARCH_QUALITY_QUALIFIED=0
    export PUPPYPI_MEMORY_ENABLED=0 PUPPYPI_TRACKING_ENABLED=0
    export PUPPYPI_SEARCH_SCENARIO="$(jq -er '.scenario' "$fixture/manifest.json")"
    export PUPPYPI_SEARCH_SIM_SEED="$(jq -er '.seed' "$fixture/manifest.json")"
    export PUPPYPI_SEARCH_APPEARANCE_SEED="$(jq -er '.appearance_seed' "$fixture/manifest.json")"
    export PUPPYPI_SEARCH_VIEW_BUDGET="$(jq -er '.view_budget' "$fixture/manifest.json")"
    unset OPENAI_API_KEY PUPPYPI_OPERATOR_TOKEN

    npm --prefix web run build -- --outDir "$PUPPYPI_APP_STATIC_DIR" >"$output/operator-build.log" 2>&1
    npm --prefix web run build -- --config vite.admin.config.ts --outDir "$output/admin-static" >"$output/admin-build.log" 2>&1
}

start_calibrated_host() {
    "$@" --port "$app_port" --admin-port "$admin_port" \
        --admin-static-dir "$output/admin-static" --credentials-dir "$output/credentials" \
        >"$output/host.log" 2>&1 &
    host=$!
    operator_url="http://127.0.0.1:$app_port"
    admin_url="http://127.0.0.1:$admin_port"
    for _ in {1..160}; do
        if curl -fsS "$operator_url/api/health" >/dev/null 2>&1 &&
           curl -fsS "$admin_url/" >/dev/null 2>&1; then break; fi
        kill -0 "$host"
        sleep .25
    done
    curl -fsS "$operator_url/api/health" >/dev/null
    curl -fsS "$admin_url/" >/dev/null
}

record_calibrated_fingerprints() {
    .venv-dev/bin/python tests/acceptance/common/deployment_fingerprints.py \
        --deployment-id "${output##*/}" \
        --app-root "$PWD" --data-dir "$TEACH_FIND_DATA_DIR" --entrypoint "$1" \
        --bundle-dir "$PUPPYPI_APP_STATIC_DIR" --bundle-dir "$output/admin-static" \
        >"$output/deployment-fingerprints.json"
}

stop_calibrated_host() {
    if [[ -n "$host" ]]; then
        local stop_signal="${1:-TERM}" status=0
        kill -s "$stop_signal" "$host" 2>/dev/null || true
        wait "$host" || status=$?
        host=
        if [[ "$stop_signal" == KILL ]]; then
            [[ "$status" == 137 ]]
        else
            [[ "$status" == 0 || "$status" == 143 || ( "${2:-0}" == 130 && "$status" == 130 ) ]]
        fi
    fi
}

cleanup_calibrated_host() {
    local run_status=$? teardown_status=0
    trap '' HUP INT TERM
    trap - EXIT
    stop_calibrated_host TERM "$run_status" || teardown_status=1
    if [[ -n "$(ss -ltnH "( sport = :$app_port or sport = :$admin_port )")" ]]; then
        printf 'An owned listener survived teardown.\n' >&2
        teardown_status=1
    fi
    printf '{"run_exit_code":%d,"teardown_exit_code":%d}\n' "$run_status" "$teardown_status" \
        >"$output/teardown-status.json"
    if (( teardown_status != 0 )); then exit "$teardown_status"; fi
    exit "$run_status"
}
