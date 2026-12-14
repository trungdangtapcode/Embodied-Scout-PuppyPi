import { setTimeout as wait } from "node:timers/promises";
import { expect } from "../../../../web/node_modules/@playwright/test/index.mjs";

// Only browser GETs fail. Do not replace the live camera or inject host state.
export async function interruptDisplay({ page, nav, output, state, until, evidence }) {
  const path = "**/api/frame.jpg?*";
  const blocked = [];
  const reject = (route) => {
    blocked.push(Date.now());
    return route.abort("timedout");
  };
  await nav("Drive").click();
  await nav("Arm controls").click();
  await expect(nav("Forward")).toBeEnabled({ timeout: 10000 });
  await nav("Forward").hover();
  await page.mouse.down();
  const gap = { blocked };
  try {
    gap.moving = await until(state, (s) => s.armed && s.vx > 0, "start before display outage", 6000);
    await page.route(path, reject);
    gap.start = Date.now();
    gap.zero = await until(state, (s) => !s.vx && s.last_ack_at !== gap.moving.last_ack_at &&
      s.stops > gap.moving.stops, "stop during display outage", 6000);
    while (Date.now() - gap.start < 6000) {
      expect((await state()).vx).toBe(0);
      await wait(80);
    }
    expect(blocked.length).toBeGreaterThan(1);
    gap.offline = await state();
    expect(gap.offline.frame).not.toEqual(gap.moving.frame);
    const last = await page.evaluate(() => window.painted.at(-1));
    expect(Date.now() - last.at).toBeGreaterThan(4000);
    await page.screenshot({ path: output + "/no-display.png" });
    gap.restore = Date.now();
    await page.unroute(path, reject);
    await page.waitForFunction((id) => window.painted.at(-1)?.frame !== id, last.frame, { timeout: 12000 });
    gap.recovered = Date.now();
    while (Date.now() - gap.recovered < 2000) {
      const current = await state();
      expect(current.vx).toBe(0);
      expect(current.commands).toBe(gap.zero.commands);
      await wait(80);
    }
    await page.screenshot({ path: output + "/restored.png" });
  } finally {
    evidence("display-gap", gap);
    await page.mouse.up();
    await page.unroute(path, reject);
  }
  await nav("STOP").click();
  await until(state, (s) => !s.armed && !s.vx && s.stop_acknowledged, "confirmed stop", 6000);
  await expect(nav("Arm controls")).toBeEnabled({ timeout: 12000 });
}
