# shellcheck shell=bash
# Each entry declares the runtime profile, browser entry point and required reports.
# shellcheck disable=SC2034
declare -Ar compose_scenarios=(
    [operator]="gazebo operator/walkthrough.mjs exploratory-result.json"
    [replay-missing-image]="gazebo recording/replay-missing-image.mjs replay-missing-image-results.json"
    [replay-deletion]="gazebo recording/replay-deletion.mjs replay-deletion.json"
    [session-boundary]="gazebo operator/session-boundary.mjs session-boundary.json"
    [control-ownership]="gazebo operator/control-ownership.mjs control-ownership.json"
    [camera-replacement]="gazebo operator/camera-replacement.mjs camera-replacement.json"
    [workspace-tools]="gazebo operator/workspace-tools.mjs workspace-tools.json"
    [archive]="gazebo telemetry/archive.mjs archive-results.json"
    [archive-duration]="gazebo telemetry/archive-duration.mjs archive-duration-results.json"
    [archive-recovery]="gazebo telemetry/archive-duration.mjs archive-duration-results.json"
    [archive-history]="gazebo telemetry/archive-history.mjs archive-history.json"
    [collector-recovery]="gazebo telemetry/collector-recovery.mjs collector-recovery-results.json"
    [recording-storage]="gazebo recording/recording-storage.mjs recording-storage-results.json"
    [sdk-crash-teardown]="gazebo lifecycle/sdk-crash-teardown.mjs sdk-crash-teardown.json"
    [android-connection]="android - android/result.json"
    [engine-restart]="private-engine lifecycle/engine-restart.mjs engine-restart-results.json compose-exit.json engine-stop.json engine-start.json cleanup.json"
    [engine-crash-restart]="private-engine lifecycle/engine-restart.mjs engine-restart-results.json compose-exit.json engine-stop.json engine-start.json cleanup.json"
)
