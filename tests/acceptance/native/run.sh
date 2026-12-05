#!/usr/bin/env bash
set -euo pipefail

launcher_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=tests/acceptance/native/scenarios.sh
source "$launcher_dir/scenarios.sh"
selected="${1:?Supply a native case. Use --list to list cases.}"

if [[ "$selected" == --list || "$selected" == --list-with-evidence ]]; then
    for name in "${!native_scenarios[@]}"; do
        read -r profile mode reports <<<"${native_scenarios[$name]}"
        if [[ "$selected" == --list ]]; then
            printf '%s\t%s\n' "$name" "$profile"
        else
            printf '%s\t%s\t%s\n' "$name" "$profile" "$reports"
        fi
    done | LC_ALL=C sort
    exit
fi
if [[ ! "$selected" =~ ^[a-z][a-z-]*$ || ! -v 'native_scenarios[$selected]' ]]; then
    printf 'Unknown native acceptance case: %s\n' "$selected" >&2
    exit 2
fi
read -r profile mode _ <<<"${native_scenarios[$selected]}"
case "$profile" in
    native-tracking|native-tracking-source)
        exec bash "$launcher_dir/../tracking/run.sh" "$mode"
        ;;
    native-search)
        exec bash "$launcher_dir/../search/admin-worker.sh" "${SCOUT_NATIVE_SEARCH_CASE:?Supply a frozen Search case.}"
        ;;
    native-vision)
        export SCOUT_VISION_TEST_SHUTDOWN="$mode"
        exec bash "$launcher_dir/../vision/admin-worker.sh" "${SCOUT_NATIVE_SEARCH_CASE:?Supply a frozen Search case.}"
        ;;
esac
