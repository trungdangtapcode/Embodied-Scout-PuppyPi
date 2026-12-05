export const minimumForwardTravelCm = 0.5;
export const stopWindowMs = 500;
export const stopEndpointLimitCm = 1;
// The independent Gazebo pose reader samples every 20 ms. Allow one
// missed read plus 10 ms of jitter while preserving both time brackets.
const nativePoseGapLimitMs = 50;

export function planarDistanceCm(a, b) {
  return 100 * Math.hypot(b.x_m - a.x_m, b.y_m - a.y_m);
}

export function yawChangeRad(before, after) {
  const delta = after.yaw_rad - before.yaw_rad;
  return Math.atan2(Math.sin(delta), Math.cos(delta));
}

export function measureStopWindow(samples, acknowledgedAt) {
  const ackMs = Date.parse(acknowledgedAt);
  const before = samples.findLast(sample => sample.receivedAtMs < ackMs) ?? null;
  const after = samples.find(sample => sample.receivedAtMs >= ackMs) ?? null;
  const end = samples.find(sample => sample.receivedAtMs >= ackMs + stopWindowMs) ?? null;
  const postAck = after && end
    ? samples.filter(sample => sample.receivedAtMs >= after.receivedAtMs && sample.receivedAtMs <= end.receivedAtMs)
    : [];
  const gaps = postAck.slice(1).map((sample, index) => sample.receivedAtMs - postAck[index].receivedAtMs);
  return {
    acknowledged_at: acknowledgedAt,
    coverage_complete: Boolean(before && after && end && postAck.length >= 3),
    before_ack: before,
    after_ack: after,
    window_end: end,
    pre_ack_sample_age_ms: before ? ackMs - before.receivedAtMs : null,
    first_post_ack_sample_ms: after ? after.receivedAtMs - ackMs : null,
    end_sample_overshoot_ms: end ? end.receivedAtMs - (ackMs + stopWindowMs) : null,
    distinct_post_ack_samples: postAck.length,
    max_post_ack_sample_gap_ms: gaps.length ? Math.max(...gaps) : null,
    observed_peak_post_ack_cm: postAck.length
      ? Math.max(...postAck.map(sample => planarDistanceCm(after.pose, sample.pose)))
      : null,
    observed_pre_ack_to_end_cm: before && end ? planarDistanceCm(before.pose, end.pose) : null,
    observed_pre_ack_to_end_yaw_rad: before && end ? yawChangeRad(before.pose, end.pose) : null,
    observed_peak_post_ack_yaw_rad: postAck.length
      ? Math.max(...postAck.map(sample => Math.abs(yawChangeRad(after.pose, sample.pose))))
      : null,
  };
}

export function measureNativeStopWindow(samples, acknowledgedAt) {
  const window = measureStopWindow(samples, acknowledgedAt);
  const first = samples.indexOf(window.before_ack);
  const last = samples.indexOf(window.window_end);
  const included = first >= 0 && last > first ? samples.slice(first, last + 1) : [];
  const gaps = included.slice(1).map((sample, i) => sample.receivedAtMs - included[i].receivedAtMs);
  const maxGap = gaps.length ? Math.max(...gaps) : null;
  const issue = !window.coverage_complete || !gaps.length ? "missing_bracket_or_samples"
    : gaps.some(gap => !Number.isFinite(gap) || gap <= 0) ? "unordered_samples"
    : maxGap > nativePoseGapLimitMs ? "sample_gap_exceeded"
    : null;
  return {
    ...window,
    coverage_complete: issue === null,
    native_coverage_issue: issue,
    native_max_gap_ms: maxGap,
    native_gap_limit_ms: nativePoseGapLimitMs,
  };
}

export function sdkStopTiming(state, previous, triggerMs) {
  const backend = state.simulation?.backend_status;
  if (!previous || backend?.latest_sdk_target?.session !== previous.session) return null;
  const callback = backend.last_motion_stop;
  const publication = backend.last_published_stop_target;
  if (!callback || !publication || callback.stop_count <= previous.stop_count ||
      callback.command_count < previous.command_count || publication.sdk_session !== previous.session ||
      publication.stop_count !== callback.stop_count)
    return null;
  const startedMs = callback.callback_entered_unix_ns / 1_000_000;
  const returnedMs = callback.callback_returned_unix_ns / 1_000_000;
  const publishedMs = publication.published_unix_ns / 1_000_000;
  if (!Number.isFinite(publishedMs) || !(triggerMs <= startedMs && startedMs <= returnedMs && returnedMs <= publishedMs))
    return null;
  const relayHaltMs = state.simulation.last_armed_halt_admitted_unix_ns / 1_000_000;
  const refreshed = backend.last_fully_refreshed_stop_target;
  const changed = backend.last_changed_stop_target;
  const sameStop = target => target?.sdk_session === previous.session &&
    target.stop_count === callback.stop_count && target.published_unix_ns >= publication.published_unix_ns;
  return {
    callback, publication, startedMs, returnedMs, publishedMs,
    relayHaltMs: relayHaltMs >= triggerMs && relayHaltMs <= startedMs ? relayHaltMs : null,
    refreshedPublication: sameStop(refreshed) ? refreshed : null,
    latestChangedPublication: sameStop(changed) ? changed : null,
  };
}

export function requestedPulseWindow(publication) {
  const names = Object.keys(publication?.joint_positions_rad ?? {});
  const written = publication?.accepted_pulse_monotonic_by_joint;
  const durations = publication?.accepted_pulse_duration_s_by_joint;
  const published = publication?.published_monotonic;
  if (names.length !== 8 || !written || !durations || !Number.isFinite(published) ||
      !names.every(name => Number.isFinite(written[name]) && Number.isFinite(durations[name]) &&
        durations[name] >= 0 && written[name] <= published))
    return null;
  const remaining = Object.fromEntries(names.map(name => [
    name, 1000 * Math.max(0, written[name] + durations[name] - published),
  ]));
  return {
    durations_s_by_joint: durations,
    remaining_ms_at_publication_by_joint: remaining,
    latest_requested_end_unix_ms: publication.published_unix_ns / 1_000_000 + Math.max(...Object.values(remaining)),
  };
}

export function observedExcursionAfter(samples, lowerMs, upperMs) {
  const inside = samples.filter(sample => sample.receivedAtMs >= lowerMs && sample.receivedAtMs <= upperMs);
  return {
    first_pose: inside[0] ?? null,
    last_pose: inside.at(-1) ?? null,
    sampled_poses: inside.length,
    observed_peak_cm: inside.length >= 2
      ? Math.max(...inside.map(sample => planarDistanceCm(inside[0].pose, sample.pose))) : null,
  };
}

export function postCallbackWrites(publication, callback) {
  const accepted = publication.accepted_pulse_monotonic_by_joint;
  const names = Object.keys(publication.joint_positions_rad ?? {});
  const boundary = callback.callback_returned_monotonic;
  if (names.length !== 8 || !accepted || !Number.isFinite(boundary) ||
      !names.every(name => Number.isFinite(accepted[name])))
    return null;
  return names.filter(name => accepted[name] > boundary);
}

export function measureJointTargets(samples, publication, endMs, toleranceRad) {
  const positions = publication.joint_positions_rad;
  const names = Object.keys(positions ?? {});
  const from = publication.published_unix_ns / 1_000_000;
  if (names.length !== 8 || !Number.isFinite(from) || !Number.isFinite(toleranceRad))
    return null;
  const observations = [];
  for (const { jointFeedback } of samples) {
    const at = jointFeedback?.received_unix_ns / 1_000_000;
    if (!Number.isFinite(at) || at < from || at > endMs || at <= (observations.at(-1)?.received_at_ms ?? 0))
      continue;
    const errors = names.map(name => Math.abs(jointFeedback.positions_rad?.[name] - positions[name]));
    if (errors.every(Number.isFinite))
      observations.push({ received_at_ms: at, max_error_rad: Math.max(...errors) });
  }
  let firstInside = null;
  let longestMs = 0;
  for (const { received_at_ms, max_error_rad } of observations) {
    if (max_error_rad <= toleranceRad) {
      firstInside ??= received_at_ms;
      longestMs = Math.max(longestMs, received_at_ms - firstInside);
    } else {
      firstInside = null;
    }
  }
  return {
    tolerance_rad: toleranceRad,
    distinct_joint_observations: observations.length,
    smallest_max_error_rad: observations.length ? Math.min(...observations.map(item => item.max_error_rad)) : null,
    longest_observed_interval_in_tolerance_ms: longestMs,
    max_joint_sample_gap_ms: observations.length >= 2 ? Math.max(...observations.slice(1).map(
      (item, index) => item.received_at_ms - observations[index].received_at_ms,
    )) : null,
  };
}

export function measureControllerTargets(samples, publication, endMs) {
  const targets = publication.joint_positions_rad;
  const publishedMs = publication.published_unix_ns / 1_000_000;
  const discarded = samples.at(-1)?.controllerFeedback?.discarded ?? null;
  const states = samples.flatMap(sample => sample.controllerFeedback?.states ?? []);
  const byTime = (a, b) => a.received_unix_ns - b.received_unix_ns;
  const joints = Object.entries(targets).map(([joint, target]) => {
    const jointStates = states.filter(state => state.joint === joint).sort(byTime);
    const matches = state => Math.abs(state.target_rad - target) <= 1e-9;
    const before = jointStates.findLast(state => state.received_unix_ns / 1_000_000 < publishedMs);
    const after = jointStates.filter(state => {
      const receiptMs = state.received_unix_ns / 1_000_000;
      return receiptMs >= publishedMs && receiptMs <= endMs;
    });
    const matching = after.find(matches);
    return {
      joint,
      target_rad: target,
      matched_before_publication: before ? matches(before) : null,
      post_publication_observations: after.length,
      first_matching_state: matching ?? null,
      observed_at_ms_after_publication: matching ? matching.received_unix_ns / 1_000_000 - publishedMs : null,
    };
  });
  const complete = joints.length === 8 && joints.every(joint => joint.first_matching_state !== null);
  const allMatchesMs = complete ? Math.max(...joints.map(joint => joint.observed_at_ms_after_publication)) : null;
  return {
    discarded_observations: discarded,
    joints,
    all_targets_seen_ms_after_publication: allMatchesMs,
    motion_after_last_first_match: complete ? observedExcursionAfter(samples, publishedMs + allMatchesMs, endMs) : null,
  };
}

export function forwardTravelCm(origin, current) {
  return 100 * (
    (current.x_m - origin.x_m) * Math.cos(origin.yaw_rad) +
    (current.y_m - origin.y_m) * Math.sin(origin.yaw_rad)
  );
}

export function forwardPoseSample(state) {
  const measured = state.telemetry.measured_pose;
  if (measured?.source !== "gazebo_model_states_world_diagnostic_only" ||
      !measured.fresh || !Number.isFinite(measured.received_unix_ns) ||
      !(state.control.command.vx_cm_s > 0)) {
    return null;
  }
  return {
    receivedAtMs: measured.received_unix_ns / 1_000_000,
    pose: measured.pose,
    cameraSession: state.camera.provenance.session_id,
    sdkCommandCount: state.simulation.backend_status.latest_sdk_target.command_count,
  };
}

export function measuredForwardOverlap(samples, observation, gesture) {
  const usable = samples.filter(sample => sample && sample.cameraSession &&
    sample.receivedAtMs >= gesture.startedAt && sample.receivedAtMs <= gesture.releasedAt);
  const before = usable.findLast(sample => sample.receivedAtMs <= observation.inference_started_unix_ms);
  const after = usable.find(sample => sample.receivedAtMs >= observation.inference_finished_unix_ms);
  if (!before || !after || before.cameraSession !== after.cameraSession ||
      !(after.receivedAtMs > before.receivedAtMs)) return null;
  const displacementCm = forwardTravelCm(before.pose, after.pose);
  return displacementCm > minimumForwardTravelCm ? { before, after, displacementCm } : null;
}
