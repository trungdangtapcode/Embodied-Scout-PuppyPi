import test from "node:test";
import assert from "node:assert/strict";
import { DriveDiagnostics } from "../src/features/drive/driveDiagnostics.ts";
import { frameAgeBound } from "../src/shared/latestFrame.ts";

test("frame age includes response transfer and elapsed time without phone wall clock", () => {
  assert.equal(frameAgeBound(140, 400, 1000, 1100), 640);
  assert.equal(frameAgeBound(140, 400, 1000, 1600), 1140);
  assert.equal(frameAgeBound(undefined, 400, 1000, 1100), Infinity);
  assert.equal(frameAgeBound(140, 400, 1200, 1100), Infinity);
  assert.equal(frameAgeBound(NaN, 400, 1000, 1100), Infinity);
});
test("old intent ACK and duplicate paint cannot qualify a new input", () => {
  const d = new DriveDiagnostics();
  const old = d.begin();
  d.sent();
  const current = d.begin();
  d.status({ intent_id: old, first_adapter_ack_ms: 10 });
  assert.equal(d.snapshot().inputToAdapterReplyMs, null);
  d.painted("frame-one");
  d.painted("frame-one");
  assert.equal(d.paints.length, 1);
  d.status({ intent_id: current, first_adapter_ack_ms: 10 });
  assert.notEqual(d.snapshot().inputToAdapterReplyMs, null);
  d.painted("frame-one");
  assert.equal(d.snapshot().inputToNewPaintMs, null);
  d.painted("frame-two");
  assert.notEqual(d.snapshot().inputToNewPaintMs, null);
});

test("a pre-motion source cannot qualify the post-motion display metric", () => {
  const d = new DriveDiagnostics();
  const intent_id = d.begin();
  d.painted("before", "2026-11-04T00:00:00.000Z");
  d.status({
    intent_id,
    first_adapter_ack_ms: 10,
    first_motion_threshold_ms: 200,
    first_motion_sample_unix_ms: Date.parse("2026-11-04T00:00:00.500Z"),
  });
  d.painted("still-before", "2026-11-04T00:00:00.400Z");
  assert.equal(d.snapshot().inputToMotionFrameMs, null);
  d.painted("after", "2026-11-04T00:00:00.600Z");
  assert.notEqual(d.snapshot().inputToMotionFrameMs, null);
});

test("explicit rearm resets prior input timing without discarding display cadence", () => {
  const d = new DriveDiagnostics();
  const id = d.begin();
  d.painted("recorded-frame");
  d.status({ intent_id: id, first_adapter_ack_ms: 1 });
  assert.notEqual(d.snapshot().inputToAdapterReplyMs, null);
  d.resetForArm();
  assert.equal(d.snapshot().intentId, null);
  assert.equal(d.snapshot().inputToAdapterReplyMs, null);
  assert.equal(d.paints.length, 1);
});
