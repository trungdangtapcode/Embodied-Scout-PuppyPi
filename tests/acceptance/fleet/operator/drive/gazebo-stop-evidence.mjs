import {
  measureControllerTargets, measureJointTargets, measureNativeStopWindow, observedExcursionAfter,
  planarDistanceCm, postCallbackWrites, requestedPulseWindow, stopEndpointLimitCm, stopWindowMs,
} from "../../support/measured-motion.mjs";

export function nativeEndpointPassed(window) {
  const distance = window?.observed_pre_ack_to_end_cm;
  return window?.coverage_complete === true && Number.isFinite(distance) && distance < stopEndpointLimitCm;
}

export function measureGazeboStop(
  probe, { startedAtMs, triggerAtMs, zeroAck, sdkTiming, withControllers },
) {
  const windowEndMs = Date.parse(zeroAck) + stopWindowMs;
  const examples = probe.samples.filter(sample =>
    sample.receivedAtMs >= startedAtMs - 200 && sample.receivedAtMs <= windowEndMs + 180);
  const window = measureNativeStopWindow(examples, zeroAck);
  const beforeTrigger = examples.findLast(sample => sample.receivedAtMs <= triggerAtMs);
  window.trigger_unix_ms = triggerAtMs;
  window.before_trigger = beforeTrigger;
  window.observed_trigger_to_end_cm = beforeTrigger && window.window_end
    ? planarDistanceCm(beforeTrigger.pose, window.window_end.pose) : null;

  if (!sdkTiming || !window.window_end) {
    return { window, sdkJointEvidence: null, controllerEvidence: null };
  }

  const endMs = window.window_end.receivedAtMs;
  const afterPublication = examples.filter(sample =>
    sample.receivedAtMs >= sdkTiming.publishedMs && sample.receivedAtMs <= endMs);
  window.first_pose_after_stop_target = afterPublication[0] ?? null;
  window.observed_peak_after_stop_target_cm = afterPublication.length >= 2
    ? Math.max(...afterPublication.map(sample => planarDistanceCm(afterPublication[0].pose, sample.pose)))
    : null;
  const changed = sdkTiming.latestChangedPublication;
  const requested = requestedPulseWindow(changed);
  const jointTargets = publication => measureJointTargets(examples, publication, endMs, probe.jointToleranceRad);
  const sdkJointEvidence = {
    joints_written_after_callback_at_first_publication: postCallbackWrites(sdkTiming.publication, sdkTiming.callback),
    feedback_relative_to_first_publication: jointTargets(sdkTiming.publication),
    feedback_relative_to_refreshed_publication: sdkTiming.refreshedPublication
      ? jointTargets(sdkTiming.refreshedPublication) : null,
    feedback_relative_to_latest_changed_publication: changed ? jointTargets(changed) : null,
    requested_window_at_first_publication: requestedPulseWindow(sdkTiming.publication),
    requested_window_at_latest_changed_publication: requested,
    motion_after_latest_changed_publication: changed ? observedExcursionAfter(
      examples, changed.published_unix_ns / 1_000_000, endMs,
    ) : null,
    motion_after_requested_duration: requested ? observedExcursionAfter(
      examples, requested.latest_requested_end_unix_ms, endMs,
    ) : null,
  };
  const controllerEvidence = withControllers && changed ? measureControllerTargets(examples, changed, endMs) : null;
  return { window, sdkJointEvidence, controllerEvidence };
}
