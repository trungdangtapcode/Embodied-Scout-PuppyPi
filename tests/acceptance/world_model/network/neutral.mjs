import { readFileSync } from "node:fs";
import { setTimeout as wait } from "node:timers/promises";
import { expect } from "../../../../web/node_modules/@playwright/test/index.mjs";

async function press(page, nav, until, state, sign) {
  const direction = nav(sign > 0 ? "Forward" : "Reverse");
  await expect(direction).toBeEnabled({ timeout: 3000 });
  if (sign > 0) {
    await direction.focus();
    await page.keyboard.down("Space");
  } else {
    await direction.hover();
    await page.mouse.down();
  }
  let moving;
  try {
    moving = await until(state, (s) => s.armed && sign * s.vx > 0, "new press", 2400);
  } finally {
    if (sign > 0) await page.keyboard.up("Space");
    else await page.mouse.up();
  }
  const stopped = await until(state, (s) => s.armed && !s.vx && s.stop_acknowledged &&
    s.stops > moving.stops && s.last_ack_at !== moving.last_ack_at, "zero after input", 3000);
  return { moving, stopped };
}

// Hold only browser reads. The real camera and the ownership socket stay live.
export async function interruptNeutral({ page, nav, output, state, until, evidence, pendingReads }) {
  const path = "**/api/frame.jpg?*";
  const wire = () => readFileSync(output + "/wire.jsonl", "utf8").trim().split("\n")
    .map(JSON.parse).filter((s) => s.event === "framesent");
  const gap = { blocked: [] };
  const block = (route) => {
    gap.blocked.push(Date.now());
    return route.abort("timedout");
  };
  await nav("Drive").click();
  await nav("Arm controls").click();
  await expect(nav("Forward")).toBeEnabled({ timeout: 10000 });
  await page.route(path, block);
  try {
    // A fixed delay let an outstanding GET finish between the two presses.
    // Require the actual reads and browser paint callbacks to drain first.
    await expect.poll(() => gap.blocked.length).toBeGreaterThan(0);
    await expect.poll(pendingReads, { timeout: 4500 }).toBe(0);
    await page.evaluate(async () => {
      await document.querySelector('img[alt="Robot camera view"]').decode();
      for (let i = 0; i < 3; i++) await new Promise(requestAnimationFrame);
    });
    gap.last = await page.evaluate(() => window.painted.at(-1));
    gap.forward = await press(page, nav, until, state, 1);
    gap.reverse = await press(page, nav, until, state, -1);
    gap.neutral = Date.now();
    gap.motion = wire().filter((s) => s.type === "drive");
    expect(gap.motion.map((s) => s.frame)).toEqual([gap.last.frame, gap.last.frame]);
    expect(wire().filter((s) => s.type === "release")).toHaveLength(2);
    while (Date.now() - gap.neutral < 6200) {
      const robot = await state();
      expect(robot.vx).toBe(0);
      expect(robot.commands).toBe(gap.reverse.stopped.commands);
      await wait(100);
    }
    gap.offline = await state();
    expect(gap.offline.frame).not.toBe(gap.reverse.stopped.frame);
    expect(gap.blocked.length).toBeGreaterThan(2);
    await expect(nav("Forward")).toBeDisabled();
    await expect(page.getByAltText("Robot camera view")).toBeVisible();
    await page.screenshot({ path: output + "/idle-gap.png" });
    for (const name of ["Forward", "Reverse", "Turn left", "Turn right", "Disarm and stop", "STOP"]) {
      await expect(nav(name)).toBeInViewport({ ratio: 1 });
    }
    const hint = page.locator("#drive-arm-hint");
    gap.hint = await hint.boundingBox();
    await expect(hint).toBeInViewport({ ratio: 1, timeout: 1000 });
    gap.layout = await hint.evaluate((node) => {
      const action = node.previousElementSibling;
      const label = document.createRange();
      label.selectNodeContents(action);
      const box = node.getBoundingClientRect();
      const center = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
      return {
        labelBottom: label.getBoundingClientRect().bottom, hintTop: box.top,
        shared: action.getBoundingClientRect().bottom > box.top,
        hit: center?.closest("button") === action,
      };
    });
    expect(gap.layout.labelBottom).toBeLessThanOrEqual(gap.layout.hintTop);
    if (gap.layout.shared) expect(gap.layout.hit, "Disarm target includes the hint").toBe(true);
    await page.unroute(path, block);
    await page.waitForFunction((id) => window.painted.at(-1)?.frame !== id, gap.last.frame, { timeout: 10000 });
    await wait(900);
    gap.recovered = await state();
    await page.screenshot({ path: output + "/idle-restored.png" });
    expect(gap.offline.armed && gap.recovered.armed, "Same neutral session").toBe(true);
    expect(gap.recovered.commands).toBe(gap.reverse.stopped.commands);
    expect(wire().filter((s) => s.type === "arm")).toHaveLength(1);
    expect(wire().filter((s) => s.type === "drive")).toEqual(gap.motion);
    await expect(nav("Forward")).toBeEnabled();
  } finally {
    await page.unroute(path, block);
    evidence("idle-gap", gap);
  }
  await nav("STOP").click();
  await until(state, (s) => !s.armed && !s.vx && s.stop_acknowledged, "idle session STOP", 6000);
}
