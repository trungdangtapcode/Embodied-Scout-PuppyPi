import assert from "node:assert/strict";
import test from "node:test";
import { measureLiveAcceptance } from "../../../scripts/experiments/tracking/live_acceptance.mjs";

function observation(sequence, captureMs, publicationMs, phase = "live") {
  return {
    sequence, generation: 1, frame_id: `camera:${sequence}`,
    image_sha: `image:${sequence}`, mask_sha: `mask:${sequence}`,
    stream_phase_at_claim: phase, stream_phase_after: "live",
    capture_unix_ms: captureMs, published_unix_ms: publicationMs,
    width: 640, height: 480, source: "actual_original_cutie_inference",
    provenance: { freshness_verified: true },
  };
}

test("the 6 Hz experiment verifies its scheduler and still requires 5 result FPS", () => {
  const run = {
    observations: [observation(1, 800, 1000, "handoff")],
    paints: [],
    samples: [{ server_unix_ms: 301000, status: "running", stream: { phase: "live" } }],
    final: { temporal_contract: { max_result_age_s: 1 } },
    duration_completed: true,
    offer_hz: 6,
    admission_schedule: "fixed_slots",
  };
  const report = measureLiveAcceptance(run, 6);
  assert.equal(report.checks.configured_offer_fps, true);
  assert.equal(report.thresholds.processed_fps_minimum, 5);
  assert.equal(report.status, "fail");
  assert.equal(measureLiveAcceptance(run).checks.configured_offer_fps, false);
  assert.equal(
    measureLiveAcceptance({ ...run, admission_schedule: "minimum_interval" }, 6)
      .checks.configured_offer_fps,
    false,
  );
});

test("late commit retains the model attempt and matching historical paint without live credit", () => {
  const handoff = observation(1, 800, 1000, "handoff");
  const valid = observation(2, 1000, 1400);
  const late = observation(3, 1200, 2050);
  const report = measureLiveAcceptance({
    observations: [handoff, valid, late],
    paints: [
      { ...valid, painted_client_unix_ms: 1500 },
      { ...late, painted_client_unix_ms: 2400 },
    ],
    samples: [{ server_unix_ms: 2500, status: "failed" }],
    final: { error_code: "TRACKING_RESULT_STALE", latest: late,
      temporal_contract: { max_result_age_s: 1 },
      result_age: { stage: "after_commit", observed_s: 1.1, limit_s: 1 } },
    duration_completed: false,
    offer_hz: 5,
    pinned: { anchor: handoff },
  });

  assert.equal(report.status, "fail");
  assert.equal(report.model_attempts, 2);
  assert.equal(report.processed_frames, 1);
  assert.equal(report.painted_pairs, 1);
  assert.equal(report.unmatched_paints, 0);
  assert.equal(report.historical_painted_pairs, 1);
  assert.deepEqual(report.rejected_live_attempts, [{ frame_id: "camera:3", sequence: 3, reason: "after_commit" }]);
});

test("expired handoff does not establish a live start even if its row advanced the phase", () => {
  const handoff = { ...observation(1, 800, 1700, "handoff"),
    inference_started_unix_ms: 900, inference_finished_unix_ms: 1690 };
  const report = measureLiveAcceptance({
    observations: [handoff], paints: [], samples: [{ server_unix_ms: 2000, status: "failed" }],
    final: { error_code: "TRACKING_RESULT_STALE", latest: handoff,
      temporal_contract: { max_result_age_s: 1 },
      result_age: { stage: "after_commit", observed_s: 1.05, limit_s: 1 } },
    duration_completed: false, offer_hz: 5, pinned: { anchor: handoff },
  });

  assert.equal(report.live_start_unix_ms, null);
  assert.equal(report.observed_live_s, 0);
  assert.equal(report.model_attempts, 0);
  assert.equal(report.startup_phase_times.handoff.attempts, 1);
  assert.equal(report.startup_phase_times.handoff.times.inference_wall_ms.median_ms, 790);
});

test("skipped admission timing follows the same-generation preceding model step", () => {
  const handoff = { ...observation(1, 800, 1000, "handoff"),
    inference_started_unix_ms: 900, inference_finished_unix_ms: 990 };
  const during = { ...observation(3, 940, 1210), skipped_admitted_frames: 1,
    inbox_admitted_unix_ms: 980, inference_started_unix_ms: 1010, inference_finished_unix_ms: 1200 };
  const after = { ...observation(6, 1110, 1460), skipped_admitted_frames: 2,
    inbox_admitted_unix_ms: 1205, inference_started_unix_ms: 1230, inference_finished_unix_ms: 1450 };
  const unrelated = { ...observation(8, 1300, 1710), generation: 2, skipped_admitted_frames: 1,
    inbox_admitted_unix_ms: 1457 };
  const report = measureLiveAcceptance({
    observations: [handoff, during, after, unrelated],
    paints: [],
    samples: [{ server_unix_ms: 2000, status: "running" }],
    final: { temporal_contract: { max_result_age_s: 1 } },
    duration_completed: false,
    offer_hz: 5,
    pinned: { anchor: handoff },
  });
  assert.deepEqual(report.skipped_admissions_by_selected_source_timing, {
    before_preceding_inference: 0,
    during_preceding_inference: 1,
    after_preceding_inference_before_publication_stamp: 2,
    after_preceding_publication_stamp: 0,
    missing_time_evidence: 1,
  });
  assert.equal(report.processed_frames, 3);
});

test("admission bounds use complete same-generation reads outside both window boundaries", () => {
  const handoff = observation(7, 800, 1000, "handoff");
  const read = (from, to, offered_frames, generation = 1) => ({
    request_started_unix_ms: from,
    server_unix_ms: (from + to) / 2,
    at_ms: to,
    generation,
    stream: { offered_frames },
    status: "running",
  });
  const run = {
    observations: [handoff],
    paints: [],
    samples: [
      read(950, 980, 7),
      read(990, 1010, 8),
      read(1020, 1040, 9),
      read(300960, 300980, 1503),
      read(300990, 301010, 1504),
      read(301020, 301040, 9000, 2),
      read(301050, 301065, 1505),
    ],
    duration_completed: true,
    offer_hz: 5,
    pinned: { anchor: handoff },
  };
  const { window_admissions: bounds } = measureLiveAcceptance(run);
  assert.equal(bounds.min_distinct_admissions, 1494);
  assert.equal(bounds.max_distinct_admissions, 1498);
  assert.equal(bounds.start.before.count, 7);
  assert.equal(bounds.start.after.count, 9);
  assert.equal(bounds.end.before.count, 1503);
  assert.equal(bounds.end.after.count, 1505);
  assert.equal(measureLiveAcceptance({ ...run, samples: run.samples.slice(0, -1) }).window_admissions, null);
  const regressed = [...run.samples, read(301070, 301080, 1504)];
  assert.equal(measureLiveAcceptance({ ...run, samples: regressed }).window_admissions, null);
});
