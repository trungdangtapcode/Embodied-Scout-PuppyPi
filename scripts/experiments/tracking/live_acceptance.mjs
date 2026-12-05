const requiredFps = 5;
const maximumPaintAgeMs = 1000;
const sourceWidth = 640;
const sourceHeight = 480;
export const liveDurationS = 300;

export function liveStartMs(observations, final = null) {
  return liveTransition(observations, final)?.published_unix_ms ?? null;
}

function liveTransition(observations, final) {
  const rejected = terminalStaleKey(final);
  return observations.find(
    (frame) => frame.stream_phase_after === "live" && Number.isFinite(frame.published_unix_ms) &&
      frameKey(frame) !== rejected,
  );
}

function percentile95(values) {
  const sorted = values.slice().sort((a, b) => a - b);
  return sorted[Math.ceil(0.95 * sorted.length) - 1] ?? null;
}

function frameKey(frame) {
  return JSON.stringify([frame.generation, frame.sequence, frame.frame_id, frame.image_sha, frame.mask_sha]);
}

function terminalStaleKey(final) {
  return final?.error_code === "TRACKING_RESULT_STALE" && final.latest ? frameKey(final.latest) : null;
}

function phaseTimes(attempts) {
  const phases = {
    capture_to_inbox_stamp_ms: (frame) => frame.inbox_admitted_unix_ms - frame.capture_unix_ms,
    inbox_stamp_to_claim_ms: (frame) => frame.claim_completed_unix_ms - frame.inbox_admitted_unix_ms,
    claim_to_inference_ms: (frame) => frame.sequence > 0
      ? frame.inference_started_unix_ms - frame.claim_completed_unix_ms : NaN,
    inference_wall_ms: (frame) => frame.inference_finished_unix_ms - frame.inference_started_unix_ms,
    inference_process_cpu_ms: (frame) => frame.step_process_cpu_s * 1000,
    inference_to_publication_stamp_ms: (frame) => frame.published_unix_ms - frame.inference_finished_unix_ms,
  };
  return Object.fromEntries(Object.entries(phases).map(([name, measure]) => {
    const values = attempts.map(measure).filter(value => Number.isFinite(value) && value >= 0)
      .sort((a, b) => a - b);
    const middle = Math.floor(values.length / 2);
    const median = values.length % 2 ? values[middle] : (values[middle - 1] + values[middle]) / 2;
    return [name, { samples: values.length, median_ms: values.length ? median : null, p95_ms: percentile95(values) }];
  }));
}

function skippedAdmissionTiming(observations, attempts) {
  const key = (generation, sequence) => `${generation}:${sequence}`;
  const bySequence = new Map(observations.map(frame => [key(frame.generation, frame.sequence), frame]));
  const counts = {
    before_preceding_inference: 0,
    during_preceding_inference: 0,
    after_preceding_inference_before_publication_stamp: 0,
    after_preceding_publication_stamp: 0,
    missing_time_evidence: 0,
  };
  for (const frame of attempts) {
    const skipped = frame.skipped_admitted_frames;
    if (!Number.isSafeInteger(skipped) || skipped < 1) continue;
    const previous = bySequence.get(key(frame.generation, frame.sequence - skipped - 1));
    const admit = frame.inbox_admitted_unix_ms;
    const start = previous?.inference_started_unix_ms;
    const end = previous?.inference_finished_unix_ms;
    const published = previous?.published_unix_ms;
    if (![admit, start, end, published].every(Number.isFinite) || end < start || published < end) {
      counts.missing_time_evidence += skipped;
    } else if (admit < start) {
      counts.before_preceding_inference += skipped;
    } else if (admit <= end) {
      counts.during_preceding_inference += skipped;
    } else if (admit <= published) {
      counts.after_preceding_inference_before_publication_stamp += skipped;
    } else {
      counts.after_preceding_publication_stamp += skipped;
    }
  }
  // Classify by the next selected source's admission. Replaced rows have no retained timestamp.
  return counts;
}

function admissionWindow(samples, generation, start, end) {
  if (!Number.isSafeInteger(generation) || !(end > start)) return null;
  let previous = -1;
  const reads = [];
  for (const sample of samples) {
    const { request_started_unix_ms: began, server_unix_ms: server, at_ms: received } = sample;
    const count = sample.stream?.offered_frames;
    if (sample.generation !== generation || !Number.isSafeInteger(count) || count < 0 ||
        ![began, server, received].every(Number.isFinite)) continue;
    // Date.now() rounds to integer milliseconds. Extend the receipt bound
    // to cover the remainder of that millisecond.
    const finished = received + 1;
    if (began > server || server > finished || count < previous) return null;
    reads.push({ began, finished, count });
    previous = count;
  }
  const bracket = (boundary) => ({
    before: reads.findLast((read) => read.finished <= boundary) ?? null,
    after: reads.find((read) => read.began >= boundary) ?? null,
  });
  // A counter read can occur anywhere between request and response.
  // Crossing a boundary is insufficient to use that read for either side.
  const first = bracket(start);
  const last = bracket(end);
  if (!first.before || !first.after || !last.before || !last.after) return null;
  return {
    min_distinct_admissions: Math.max(0, last.before.count - first.after.count),
    max_distinct_admissions: last.after.count - first.before.count,
    start: first,
    end: last,
  };
}

export function measureLiveAcceptance(run, expectedOfferHz = requiredFps) {
  const transition = liveTransition(run.observations, run.final);
  const start = transition?.published_unix_ms ?? null;
  const end = start === null ? null : start + liveDurationS * 1000;
  const lastSample = run.samples.at(-1);
  const observedUntil = start === null ? null : Math.min(lastSample?.server_unix_ms ?? start, end);
  const elapsedS = start === null ? 0 : Math.max(0, (observedUntil - start) / 1000);
  const attempts = run.observations.filter(
    (frame) =>
      start !== null &&
      frame.stream_phase_at_claim === "live" &&
      frame.published_unix_ms > start &&
      frame.published_unix_ms <= observedUntil,
  );
  const maxResultAgeMs = run.final?.temporal_contract?.max_result_age_s * 1000;
  // A late result can be retained in SQLite for historical inspection. A
  // post-commit failure also invalidates a record stamped before its deadline.
  const failedKey = terminalStaleKey(run.final);
  const rejected = new Map();
  const frames = attempts.filter((frame) => {
    const age = frame.published_unix_ms - frame.capture_unix_ms;
    const key = frameKey(frame);
    let reason;
    if (key === failedKey) {
      reason = run.final.result_age?.stage ?? "result_stale";
    } else if (!(Number.isFinite(maxResultAgeMs) && maxResultAgeMs > 0 && age >= 0 && age <= maxResultAgeMs)) {
      reason = "unqualified_publication_age";
    }
    if (reason) rejected.set(key, { frame_id: frame.frame_id, sequence: frame.sequence, reason });
    return !reason;
  });
  const published = new Map(frames.map((frame) => [frame.frame_id, frame]));
  const painted = new Map();
  const historicalPaints = new Set();
  let unmatchedPaints = 0;
  for (const paint of run.paints) {
    if (start === null || paint.stream_phase_at_claim !== "live" ||
        paint.painted_client_unix_ms <= start || paint.painted_client_unix_ms > observedUntil)
      continue;
    const paintKey = frameKey(paint);
    if (rejected.has(paintKey)) {
      historicalPaints.add(paintKey);
      continue;
    }
    const frame = published.get(paint.frame_id);
    const age = paint.painted_client_unix_ms - (frame?.capture_unix_ms ?? NaN);
    if (
      !frame ||
      frameKey(frame) !== paintKey ||
      !Number.isFinite(age) ||
      age < 0 ||
      paint.painted_client_unix_ms < frame.published_unix_ms
    ) {
      unmatchedPaints++;
      continue;
    }
    if (!painted.has(frame.frame_id))
      painted.set(frame.frame_id, {
        at_ms: paint.painted_client_unix_ms,
        age_ms: age,
        publication_delay_ms: paint.painted_client_unix_ms - frame.published_unix_ms,
      });
  }
  const p95 = percentile95([...painted.values()].map((paint) => paint.age_ms));
  const intervals = frames.slice(1).map((frame, index) =>
    frame.published_unix_ms - frames[index].published_unix_ms);
  const resolutionOk = [run.pinned?.anchor, ...frames].every(
    (frame) => frame?.width === sourceWidth && frame.height === sourceHeight,
  );
  const originalObservations = frames.every(
    (frame) =>
      frame.source === "actual_original_cutie_inference" && frame.provenance?.freshness_verified,
  );
  const minutes = [];
  for (let offset = 0; offset < elapsedS; offset += 60) {
    const from = start + offset * 1000;
    const until = Math.min(from + 60_000, observedUntil);
    const count = [...published.values()].filter(
      (frame) => frame.published_unix_ms > from && frame.published_unix_ms <= until,
    ).length;
    const paints = [...painted.values()].filter((paint) => paint.at_ms > from && paint.at_ms <= until);
    minutes.push({
      elapsed_s: (until - from) / 1000,
      processed_fps: count / ((until - from) / 1000),
      painted_pairs: paints.length,
      paint_age_p95_ms: percentile95(paints.map((paint) => paint.age_ms)),
    });
  }
  const processedFps = elapsedS > 0 ? published.size / elapsedS : null;
  const startupPhaseTimes = {};
  for (const phase of ["seed", "bootstrap", "handoff"]) {
    const startup = run.observations.filter((frame) => frame.stream_phase_at_claim === phase);
    if (startup.length) startupPhaseTimes[phase] = { attempts: startup.length, times: phaseTimes(startup) };
  }
  const checks = {
    full_live_window:
      run.duration_completed && !run.failure && elapsedS === liveDurationS &&
      lastSample?.status === "running" && lastSample.stream?.phase === "live",
    configured_offer_fps: run.offer_hz === expectedOfferHz &&
      (expectedOfferHz === requiredFps || run.admission_schedule === "fixed_slots"),
    original_identified_observations: frames.length > 0 &&
      published.size === frames.length && originalObservations && resolutionOk,
    processed_fps: processedFps !== null && processedFps >= requiredFps,
    paired_display_evidence: unmatchedPaints === 0 && minutes.length > 0 &&
      minutes.every((minute) => minute.painted_pairs > 0),
    painted_age_p95: p95 !== null && p95 <= maximumPaintAgeMs,
  };
  return {
    status: Object.values(checks).every(Boolean) ? "pass" : "fail",
    checks,
    thresholds: {
      duration_s: liveDurationS,
      offer_hz: expectedOfferHz,
      processed_fps_minimum: requiredFps,
      paint_age_p95_ms_maximum: maximumPaintAgeMs,
      source_resolution: [sourceWidth, sourceHeight],
    },
    live_start_unix_ms: start,
    observed_live_s: elapsedS,
    configured_offer_hz: run.offer_hz ?? null,
    configured_admission_schedule: run.admission_schedule ?? null,
    window_admissions: admissionWindow(run.samples, transition?.generation, start, observedUntil),
    startup_phase_times: startupPhaseTimes,
    model_attempts: attempts.length,
    rejected_live_attempts: [...rejected.values()],
    attempt_phase_times: phaseTimes(attempts),
    skipped_admissions_by_selected_source_timing: skippedAdmissionTiming(run.observations, attempts),
    processed_frames: published.size,
    processed_fps: processedFps,
    publication_interval_p95_ms: percentile95(intervals),
    painted_pairs: painted.size,
    historical_painted_pairs: historicalPaints.size,
    unpainted_results: published.size - painted.size,
    painted_fps: elapsedS > 0 ? painted.size / elapsedS : null,
    unmatched_paints: unmatchedPaints,
    paint_age_p95_ms: p95,
    publication_to_paint_p95_ms: percentile95(
      [...painted.values()].map((paint) => paint.publication_delay_ms),
    ),
    minutes,
  };
}
