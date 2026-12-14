import { setTimeout as wait } from "node:timers/promises";
import { expect } from "../../../web/node_modules/@playwright/test/index.mjs";
import { forwardTravelCm, yawChangeRad } from "../fleet/support/measured-motion.mjs";
import { observeBody } from "./observe.mjs";
import { verifyUploads } from "./console.mjs";

// A fixed sequence of browser gestures, with no pose feedback into steering.
// Body, map and JPEG receipts are separate observers of the same run.
export async function visualRecovery(context, warm) {
  const { api, agent, nav: button, page, snapshot, action, until, world, state, evidence, output, runDir } = context;
  const actions = [];
  const observer = await observeBody(runDir, output + "/wall-poses.jsonl");
  const mapping = (status) => {
    expect(status.worker.map_instance_id).toBe(warm.worker.map_instance_id);
    expect(agent(status).session_id).toBe(agent(warm).session_id);
    expect(status.local.stream_state).toBe("streaming");
    expect(status.local.last_error).toBeNull();
    return agent(status);
  };

  async function press(name, duration) {
    const before = await state();
    const axis = name.startsWith("Turn") ? "yaw" : "vx";
    const sign = ["Turn right", "Reverse"].includes(name) ? -1 : 1;
    await expect(button(name)).toBeEnabled({ timeout: 10000 });
    await button(name).hover();
    await expect(button(name)).toBeEnabled();
    const start = Date.now();
    let accepted;
    await page.mouse.down();
    try {
      while (Date.now() - start < duration) {
        const sample = await state();
        expect(sample.armed).toBe(true);
        if (sample[axis] * sign > 0) accepted = sample;
        else if (accepted) throw Error("Unexpected halt during " + name);
        await wait(75);
      }
    } finally {
      await page.mouse.up();
    }
    expect(accepted?.commands, name).toBeGreaterThan(before.commands);
    const zero = await until(state, (s) => s.armed && !s.vx && !s.yaw && s.stops > accepted.stops &&
      s.sdk === before.sdk && s.last_ack_at !== accepted.last_ack_at, "release " + name, 6000);
    await wait(800);
    const after = await state();
    const status = await api();
    const session = mapping(status);
    const summary = { name, duration, start, accepted, zero, after,
      body_cm: forwardTravelCm(before.pose, after.pose),
      yaw_deg: 180 * yawChangeRad(before.pose, after.pose) / Math.PI,
      state: session.state, lost: session.consecutive_lost, integrated: status.local.integrated_frames,
      gaussians: status.worker.gaussians };
    actions.push(summary);
    evidence("wall-actions", actions);
    await page.screenshot({ path: output + "/gesture-" + actions.length + ".png" });
    console.log(name, summary.body_cm.toFixed(1), "cm", summary.yaw_deg.toFixed(1), "deg",
      summary.state, summary.lost, summary.integrated);
  }

  async function drive(steps) {
    await button("Drive").click();
    await button("Arm controls").click();
    for (const [direction, duration] of steps) await press(direction, duration);
    await button("STOP").click();
    await until(state, (s) => !s.armed && !s.vx && !s.yaw && s.stop_acknowledged, "STOP", 6000);
    await world();
  }

  try {
    await drive([["Turn right", 3800], ["Turn right", 3800], ["Forward", 3400],
      ["Forward", 3400], ["Forward", 3400]]);
    await wait(1500);
    const wall = await snapshot("wall");
    const dropped = mapping(wall);
    await wait(5000);
    const still = await snapshot("wall-still");
    const atWall = mapping(still);
    // The API retains the last 64 receipts. Keep the approach as well as
    // the return, including any overlap at the edge of the two windows.
    const approach = (await api("/world-model/stream/receipts")).receipts;
    // A live worker stays ACTIVE to accept new images during tracking loss.
    expect(dropped.state).toBe("ACTIVE");
    expect(atWall.state).toBe("ACTIVE");
    expect(dropped.last_lost).toBe(true);
    expect(atWall.last_lost).toBe(true);
    expect(atWall.consecutive_lost).toBeGreaterThan(0);
    expect(still.worker.gaussians).toBe(wall.worker.gaussians);
    expect(atWall.frames_processed).toBe(dropped.frames_processed);
    await expect(page.getByText(/Visual tracking lost/i)).toBeVisible();
    await expect(page.getByText("LOST", { exact: true })).toBeVisible();
    const canvas = page.getByLabel("3D World Map Canvas");
    await expect(canvas).toHaveAttribute("aria-description", atWall.agent_id + " (LOST · last pose)");
    await button("3DGS View").click();
    await expect(button("Snap to last pose")).toBeVisible();
    await page.screenshot({ path: output + "/lost-view.png" });
    await button("Top-Down").click();
    await drive([["Reverse", 3400], ["Reverse", 3400], ["Reverse", 3400],
      ["Turn left", 3800], ["Turn left", 3800]]);
    await wait(4000);
    const back = await snapshot("back");
    const recovered = mapping(back);
    expect(recovered.state).toBe("ACTIVE");
    expect(recovered.last_lost).toBe(false);
    expect(recovered.consecutive_lost).toBe(0);
    expect(recovered.frames_processed).toBeGreaterThan(atWall.frames_processed);
    expect(back.worker.gaussians).toBeGreaterThan(still.worker.gaussians);
    await expect(page.getByText(/Visual tracking lost/i)).toHaveCount(0);
    await expect(canvas).toHaveAttribute("aria-description", recovered.agent_id + " (ACTIVE)");
    await action("Pause", "sessions/pause");
    const paused = await snapshot("complete");
    const final = agent(paused);
    expect(final.session_id).toBe(recovered.session_id);
    expect(paused.local.stream_state).toBe("paused");
    const returned = (await api("/world-model/stream/receipts")).receipts;
    const submitted = new Map();
    for (const window of [approach, returned]) {
      expect(new Set(window.map((r) => r.frame_id)).size).toBe(window.length);
      for (const r of window) {
        expect(r.session_id).toBe(final.session_id);
        if (submitted.has(r.frame_id)) expect(r).toEqual(submitted.get(r.frame_id));
        submitted.set(r.frame_id, r);
      }
    }
    const receipts = Array.from(submitted.values());
    evidence("wall-history", receipts);
    expect(receipts).toHaveLength(paused.local.submitted_frames);
    verifyUploads(receipts);
    const lost = receipts.filter((r) => r.outcome === "LOST");
    const rescued = receipts.filter((r) => r.relocalized);
    expect(lost.length).toBeGreaterThan(0);
    expect(lost.every((r) => !r.pose && !r.is_keyframe)).toBe(true);
    expect(rescued.every((r) => r.outcome === "INTEGRATED" && r.pose)).toBe(true);
    expect(paused.local.lost_frames).toBe(lost.length);
    expect(final.lost_count).toBe(lost.length + rescued.length);
    await expect(page.getByLabel("Mapping results")).toContainText("Unmatched " + lost.length);
    await expect(page.getByText("Tracker misses " + final.lost_count)).toBeVisible();
    await page.setViewportSize({ width: 896, height: 414 });
    const misses = page.getByText("Tracker misses " + final.lost_count);
    await misses.scrollIntoViewIfNeeded();
    await expect(misses).toBeInViewport();
    const fits = await misses.evaluate((element) => {
      const row = element.closest(".world-row-item");
      return row.scrollWidth <= row.clientWidth && row.getBoundingClientRect().right <= innerWidth;
    });
    expect(fits).toBe(true);
    await page.screenshot({ path: output + "/recovered-compact.png" });
  } finally {
    await observer.close();
  }
}
