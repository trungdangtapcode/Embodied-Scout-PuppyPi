import { readFileSync } from "node:fs";
import { join } from "node:path";
import { nativeEndpointPassed } from "../gazebo-stop-evidence.mjs";
import {
  measureNativeStopWindow, planarDistanceCm, postCallbackWrites,
} from "../../../support/measured-motion.mjs";

const runs = process.argv.slice(2);
if (!runs.length) throw Error("Provide one or more hosted Drive loss artifact directories.");

function readPoses(run) {
  return readFileSync(join(run, "gazebo-pose.jsonl"), "utf8").trim().split("\n").map(line => {
    const sample = JSON.parse(line);
    if (sample.timestamp_basis !== "callback_receipt_no_source_header" ||
        ![sample.received_unix_ns, sample.pose?.x_m, sample.pose?.y_m].every(Number.isFinite)) {
      throw Error(`Invalid native pose in ${run}`);
    }
    return { pose: sample.pose, receivedAtMs: sample.received_unix_ns / 1e6 };
  });
}

function measureBeforeAck(samples, trigger, window) {
  const ack = Date.parse(window.acknowledged_at);
  const start = samples.findLastIndex(sample => sample.receivedAtMs <= trigger);
  const beforeTrigger = samples[start];
  const beforeAck = samples.indexOf(window.before_ack);
  const afterAck = samples.indexOf(window.after_ack);
  const bracket = start >= 0 && afterAck > start ? samples.slice(start, afterAck + 1) : [];
  const gaps = bracket.slice(1).map((sample, index) => sample.receivedAtMs - bracket[index].receivedAtMs);
  const maxGap = gaps.length ? Math.max(...gaps) : null;
  const issue = !Number.isFinite(trigger) || !(trigger < ack) ? "invalid_trigger_time"
    : start < 0 || beforeAck < start || afterAck < 0 || !gaps.length ? "missing_bracket"
    : gaps.some(gap => gap <= 0) ? "unordered_samples"
    : maxGap > window.native_gap_limit_ms ? "sample_gap_exceeded"
    : start === beforeAck ? "shared_endpoint_sample"
    : null;
  return {
    trigger_to_ack_ms: Number.isFinite(trigger) && trigger < ack ? ack - trigger : null,
    pre_trigger_age_ms: beforeTrigger ? trigger - beforeTrigger.receivedAtMs : null,
    pre_ack_age_ms: window.pre_ack_sample_age_ms,
    maximum_bracketing_gap_ms: maxGap,
    start_sample_ms: beforeTrigger?.receivedAtMs ?? null,
    last_pre_ack_sample_cm: issue === null ? planarDistanceCm(beforeTrigger.pose, window.before_ack.pose) : null,
    issue,
  };
}

function measureAcrossAck(window) {
  if (!window.coverage_complete) return null;
  const { before_ack: before, after_ack: after, window_end: end } = window;
  return {
    bracketing_samples_ms: after.receivedAtMs - before.receivedAtMs,
    between_samples_cm: planarDistanceCm(before.pose, after.pose),
    first_post_ack_sample_ms: window.first_post_ack_sample_ms,
    from_first_post_ack_sample_to_end_cm: planarDistanceCm(after.pose, end.pose),
  };
}

function measureSdkFromAck(sdk, acknowledgedAt) {
  const ack = Date.parse(acknowledgedAt);
  if (!sdk?.publication || !sdk.callback ||
      ![ack, sdk.startedMs, sdk.returnedMs, sdk.publishedMs].every(Number.isFinite)) return null;
  const refreshed = sdk.refreshedPublication?.published_unix_ns;
  const changed = sdk.latestChangedPublication?.published_unix_ns;
  return {
    callback_start_ms_from_ack: sdk.startedMs - ack,
    callback_wall_ms: sdk.returnedMs - sdk.startedMs,
    first_target_ms_from_ack: sdk.publishedMs - ack,
    post_callback_joint_writes_at_first_target: postCallbackWrites(sdk.publication, sdk.callback)?.length ?? null,
    all_joints_refreshed_target_ms_from_ack: Number.isFinite(refreshed) ? refreshed / 1e6 - ack : null,
    latest_changed_target_ms_from_ack: Number.isFinite(changed) ? changed / 1e6 - ack : null,
  };
}

function analyze(run) {
  const { stages } = JSON.parse(readFileSync(join(run, "drive-loss-results.json"), "utf8"));
  const samples = readPoses(run);
  const windows = stages.flatMap(({ name, native_pose_window: saved, sdk_stop_timing: sdk }) => {
    if (!saved) return [];
    const native = measureNativeStopWindow(samples, saved.acknowledged_at);
    const before = measureBeforeAck(samples, saved.trigger_unix_ms, native);
    if (before.start_sample_ms !== (saved.before_trigger?.receivedAtMs ?? null) ||
        native.before_ack?.receivedAtMs !== saved.before_ack?.receivedAtMs ||
        native.window_end?.receivedAtMs !== saved.window_end?.receivedAtMs ||
        native.observed_pre_ack_to_end_cm !== saved.observed_pre_ack_to_end_cm ||
        native.coverage_complete !== saved.coverage_complete) {
      throw Error(`Raw pose replay diverges from the hosted report for ${run}: ${name}`);
    }
    return [{
      name,
      before_ack: before,
      across_ack: measureAcrossAck(native),
      sdk_from_ack: measureSdkFromAck(sdk, saved.acknowledged_at),
      native_endpoint_cm: native.observed_pre_ack_to_end_cm,
      native_endpoint_passed: nativeEndpointPassed(native),
      native_coverage_issue: native.native_coverage_issue,
      sampled_peak_from_first_post_ack_cm: native.observed_peak_post_ack_cm,
    }];
  });
  if (!windows.length) throw Error(`No completed native Stop windows in ${run}`);
  return { run, native_pose_samples: samples.length, windows };
}

console.log(JSON.stringify(runs.map(analyze), null, 2));
