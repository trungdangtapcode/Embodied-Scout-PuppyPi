import { readFileSync } from "node:fs";
import { setTimeout as wait } from "node:timers/promises";
import { expect } from "../../../web/node_modules/@playwright/test/index.mjs";
import { forwardTravelCm } from "../fleet/support/measured-motion.mjs";

async function verifyHold({ page, output, limits }, name, start) {
  const gestures = (await page.evaluate(() => window.gestures))
    .filter((s) => s.name === name && s.at >= start);
  const down = gestures.find((s) => s.type === "pointerdown");
  const up = gestures.find((s) => s.type === "pointerup");
  expect(down).toBeDefined();
  expect(up).toBeDefined();
  // Node and Chromium use the same host clock. A short spurious release may
  // be missed between host state samples, so also check outbound messages.
  const events = readFileSync(output + "/wire.jsonl", "utf8").trim().split("\n").map(JSON.parse);
  expect(events.filter((s) => s.event === "framesent" && s.type === "release" &&
    s.at >= down.at && s.at + 2 < up.at)).toEqual([]);
  const sent = events.filter((s) => s.event === "framesent" && s.type === "drive" &&
    s.at >= down.at && s.at <= up.at + 2);
  expect(sent.length, "Observed commands for " + name).toBeGreaterThan(0);
  if (limits.lease_s >= limits.max_age_s) {
    const ids = sent.map((s) => s.frame);
    expect(ids.every(Boolean)).toBe(true);
    expect(ids, "Repeated unmodified input on an old camera ID").toEqual([...new Set(ids)]);
  }
}

// Observe one real hold and release. An early neutral or a missing
// acknowledgement fails the leg even if a later press would succeed.
export async function holdDirection(context, origin, name, ms, sign, duringMotion, onRelease) {
  const { page, nav, state, until } = context;
  await expect(nav(name)).toBeEnabled({ timeout: 10000 });
  await nav(name).hover();
  // The displayed image can expire while moving the pointer to a button.
  // Wait for actionability before pressing. Never repeat an ignored press.
  await expect(nav(name)).toBeEnabled({ timeout: 4000 });
  const start = Date.now();
  await page.mouse.down();
  let moving, firstMoving;
  try {
    while (Date.now() < start + ms) {
      const s = await state();
      if (!s.armed) throw Error("Disarmed during " + name + " " + s.reason);
      if (s.vx * sign > 0) {
        firstMoving ??= s;
        moving = s;
        if (duringMotion) await duringMotion(firstMoving, s);
      }
      else if (moving) throw Error("Unexpected halt during " + name);
      await wait(75);
    }
  } finally {
    await page.mouse.up();
  }
  const up = Date.now();
  if (onRelease) await onRelease();
  await verifyHold(context, name, start);
  if (!moving || moving.commands <= (origin.commands ?? 0)) throw Error("No Hiwonder command during " + name);
  const zero = await until(state, (s) => s.vx === 0 && s.armed && s.last_ack_at !== moving.last_ack_at &&
    s.sdk === moving.sdk && s.stops > moving.stops, "release zero", 6000);
  expect(Date.parse(zero.last_ack_at)).toBeGreaterThanOrEqual(up);
  return { name, start, up, motionStart: firstMoving.at, motionEnd: Date.parse(zero.last_ack_at), zero, origin };
}

export function pairMotion(walk, samples, receipts, worker) {
  const { motionStart, motionEnd } = walk;
  // Only count exposures between observed nonzero motion and acknowledged
  // release. Browser input and release times include independent network delays.
  const capture = (r) => Number(r.capture_unix_ns) / 1e6;
  const paired = receipts.filter((r) => r.outcome === "INTEGRATED" && capture(r) >= motionStart &&
    capture(r) <= motionEnd).map((r) => {
    const at = capture(r);
    const nearest = samples.reduce((a, b) => Math.abs(a.body_at - at) < Math.abs(b.body_at - at) ? a : b);
    return { at, frame: r.frame_id, dt_ms: nearest.body_at - at, body: nearest.pose, map: r.pose, step_ms: r.step_ms };
  });
  const first = paired.at(0), last = paired.at(-1);
  const alongBody = first && forwardTravelCm(first.body, last.body);
  const yaw = (first?.map.yaw_deg ?? 0) * Math.PI / 180;
  const estimated = first && 100 * ((last.map.z - first.map.z) * Math.cos(yaw) +
    (last.map.x - first.map.x) * Math.sin(yaw));
  Object.assign(walk, { paired, paired_body_cm: alongBody, paired_map_units_x100: estimated,
    keyframes: worker.world_keyframes, gaussians: worker.gaussians });
}
