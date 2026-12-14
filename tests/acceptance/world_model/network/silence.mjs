import { readFileSync } from "node:fs";
import { setTimeout as wait } from "node:timers/promises";
import { expect } from "../../../../web/node_modules/@playwright/test/index.mjs";

// Pause only the dedicated operator bridge. Existing TCP connections stay
// open. The host observer uses the direct port and never submits input.
export async function silentLink({ page, nav, state, until, output, evidence }, link, maxAgeS) {
  const events = () => readFileSync(output + "/wire.jsonl", "utf8").trim().split("\n").map(JSON.parse);
  const result = { timeline: link.timeline };
  await nav("Drive").click();
  await nav("Arm controls").click();
  const forward = nav("Forward");
  await expect(forward).toBeEnabled({ timeout: 10000 });
  const previous = await page.evaluate(() => window.painted.at(-1).frame);
  await page.waitForFunction((id) => window.painted.at(-1).frame !== id, previous, { timeout: 8000 });
  await forward.hover();
  await expect(forward).toBeEnabled();
  result.before = await state();
  try {
    link.freeze();
    try {
      await page.waitForFunction(() => document.querySelector('.dpad button[aria-label="Forward"]').disabled,
        undefined, { timeout: maxAgeS * 1000 + 400 });
      result.disabled = Date.now();
      result.still = await page.evaluate(() => window.painted.at(-1));
      result.lastStatus = events().filter((v) => v.type === "status").at(-1).at;
      result.untilExpiry = result.still.at + maxAgeS * 1000 - result.still.age_bound_ms - result.disabled;
      result.during = await state();
      await page.mouse.down();
    } finally {
      link.thaw();
    }
    await expect(forward).toBeEnabled({ timeout: 8500 });
    await page.waitForFunction((id) => window.painted.at(-1).frame !== id, result.still.frame, { timeout: 8000 });
    await wait(1200);
    result.after = await state();
    await page.screenshot({ path: output + "/silent-restored.png" });
    expect(result.disabled - result.lastStatus, "No control delivery at the boundary").toBeGreaterThan(1000);
    expect(result.disabled - result.still.at, "No image delivery at the boundary").toBeGreaterThan(1000);
    expect(result.untilExpiry, "Unavailable before the host image deadline").toBeGreaterThan(0);
    for (const row of [result.before, result.during, result.after]) {
      expect(row.armed && row.stop_acknowledged).toBe(true);
      expect(row.vx).toBe(0);
      expect(row.commands).toBe(result.before.commands);
      expect(row.sdk).toBe(result.before.sdk);
    }
    expect(events().filter((v) => v.type === "drive")).toHaveLength(0);
    expect(events().filter((v) => v.type === "arm")).toHaveLength(1);
  } finally {
    await page.mouse.up();
    evidence("silent-link", result);
  }
  await nav("STOP").click();
  await until(state, (s) => !s.armed && !s.vx && s.stop_acknowledged &&
    s.last_ack_at !== result.after.last_ack_at, "explicit STOP", 6000);
}
