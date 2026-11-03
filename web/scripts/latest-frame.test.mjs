import { test } from "node:test";
import assert from "node:assert/strict";
import { latestFrameReader } from "../src/latestFrame.ts";

const drain = () => new Promise((resolve) => setImmediate(resolve));
function fixture() {
  const requests = [],
    delivered = [],
    errors = [];
  const reader = latestFrameReader(
    (id, signal) =>
      new Promise((resolve, reject) => {
        requests.push({ id, signal, resolve, reject });
      }),
    (value) => delivered.push(value.id),
    (error) => errors.push(error),
    1000,
    2,
  );
  const finish = (request, source, time) =>
    request.resolve({
      frameId: source,
      capturedAt: new Date(time).toISOString(),
      blob: new Blob([source]),
      order: { session: "test-camera-session", sequence: time / 1000 },
    });
  return { reader, requests, delivered, errors, finish };
}
test("two active reads plus one latest trigger remain bounded during overload", async () => {
  const f = fixture();
  try {
    for (let i = 0; i < 100; i++) f.reader.offer(String(i));
    assert.deepEqual(
      f.requests.map((r) => r.id),
      ["0", "1"],
    );
    assert.equal(f.reader.metrics().inFlight, 2);
    assert.equal(f.reader.metrics().pending, 1);
    assert.equal(f.reader.metrics().peak, 2);
    f.finish(f.requests[0], "source-1", 1000);
    await drain();
    assert.deepEqual(
      f.requests.map((r) => r.id),
      ["0", "1", "99"],
    );
    f.finish(f.requests[1], "source-2", 2000);
    f.finish(f.requests[2], "source-3", 3000);
    await drain();
    assert.deepEqual(f.delivered, ["source-1", "source-2", "source-3"]);
  } finally {
    f.reader.close();
  }
});
test("late HTTP responses cannot repaint older source frames or duplicate frame URLs", async () => {
  const f = fixture();
  try {
    f.reader.offer("old");
    f.reader.offer("new");
    f.finish(f.requests[1], "new-source", 2000);
    await drain();
    f.finish(f.requests[0], "old-source", 1000);
    await drain();
    assert.deepEqual(f.delivered, ["new-source"]);
    f.reader.offer("other-trigger");
    f.finish(f.requests[2], "new-source", 2000);
    await drain();
    assert.deepEqual(f.delivered, ["new-source"]);
  } finally {
    f.reader.close();
  }
});
test("close aborts both reads, cancels pending work and ignores late completions", async () => {
  const f = fixture();
  f.reader.offer("1");
  f.reader.offer("2");
  f.reader.offer("3");
  f.reader.close();
  assert.ok(f.requests.every((r) => r.signal.aborted));
  f.finish(f.requests[0], "1", 1000);
  f.finish(f.requests[1], "2", 2000);
  await drain();
  assert.equal(f.requests.length, 2);
  assert.deepEqual(f.delivered, []);
  assert.deepEqual(f.errors, []);
});

test("source order remains authoritative when conservative timestamp estimates move backwards", async () => {
  const f = fixture();
  try {
    f.reader.offer("1");
    f.requests[0].resolve({
      frameId: "s:1",
      capturedAt: new Date(2000).toISOString(),
      blob: new Blob(),
      order: { session: "s", sequence: 1 },
    });
    await drain();
    f.reader.offer("2");
    f.requests[1].resolve({
      frameId: "s:2",
      capturedAt: new Date(1990).toISOString(),
      blob: new Blob(),
      order: { session: "s", sequence: 2 },
    });
    await drain();
    assert.deepEqual(f.delivered, ["s:1", "s:2"]);
  } finally {
    f.reader.close();
  }
});
