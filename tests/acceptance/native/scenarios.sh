# shellcheck shell=bash
# Runtime profile, direct launcher argument and required browser reports.
# shellcheck disable=SC2034
declare -Ar native_scenarios=(
    [tracking-duration]="native-tracking duration browser/result.json"
    [tracking-availability]="native-tracking availability browser/availability.json"
    [tracking-camera-gap]="native-tracking camera-gap browser/camera-gap.json"
    [tracking-stop-ack]="native-tracking stop-ack browser/stop-ack.json"
    [tracking-evidence-retry]="native-tracking evidence-retry browser/evidence-retry.json"
    [tracking-landscape-preview]="native-tracking landscape-preview browser/landscape-preview.json"
    [tracking-source-clock]="native-tracking-source source-clock source-clock-result.json"
    [vision-source-window]="native-tracking-source vision-source-window source-clock-result.json"
    [search-admin]="native-search search admin-search.json renderer-stop-check.json"
    [vision-admin]="native-vision TERM admin-vision.json"
    [vision-host-restart]="native-vision KILL admin-vision.json host-restart.json"
)
