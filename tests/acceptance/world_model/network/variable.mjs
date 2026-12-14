import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { setTimeout as wait } from "node:timers/promises";
import { expect } from "../../../../web/node_modules/@playwright/test/index.mjs";
import { forwardTravelCm } from "../../fleet/support/measured-motion.mjs";
import { verifyUploads } from "../console.mjs";
import { holdDirection, pairMotion } from "../motion.mjs";
import { observeBody } from "../observe.mjs";
import { linkOutage } from "./outage.mjs";

// One uninterrupted browser session. Change the link during motion,
// without reconnecting the operator or changing any command deadline.
export async function variableReception(context, warm, results) {
  const { page, state, nav, until, api, agent, evidence, output, runDir, world, snapshot } = context;
  const directory = resolve(output, "../operator-link");
  const link = linkOutage(directory, "operator");
  const [initial] = JSON.parse(readFileSync(resolve(directory, "initial.json"), "utf8"));
  const transitions = [];
  results.reception = transitions;
  const observer = await observeBody(runDir, output + "/variable-poses.jsonl");
  try {
    await nav("Drive").click();
    await nav("Arm controls").click();
    await expect(nav("Forward")).toBeEnabled({ timeout: 10000 });
    const armed = await until(state, (s) => s.armed, "initial Arm");
    const profiles = ["severe", "moderate"];
    for (const [i, direction] of ["Forward", "Reverse", "Forward", "Reverse"].entries()) {
      const sign = direction === "Forward" ? 1 : -1;
      const origin = await state();
      expect(origin).toMatchObject({ armed: true, vx: 0, sdk: armed.sdk });
      const leg = await holdDirection(context, origin, direction, 4000, sign, async (first, sample) => {
        if (profiles[i] && transitions.length === i && sample.at - first.at >= 900) {
          const phase = await link.reception(profiles[i]);
          transitions.push(phase);
          evidence("reception", transitions);
          expect(phase.qdisc.handle).toBe(initial.handle);
          expect(phase.qdisc.packets).toBeGreaterThan(transitions[i-1]?.qdisc.packets ?? 0);
        }
      });
      if (profiles[i]) expect(transitions[i]?.applied).toBeLessThan(leg.up);
      const rest = i === 1 ? 5200 : 1800;
      do {
        await wait(85);
        leg.end = await state();
        expect(leg.end).toMatchObject({ armed: true, vx: 0, yaw: 0, sdk: armed.sdk, commands: leg.zero.commands });
      } while (leg.end.at < leg.zero.at + rest);
      leg.name = direction + " " + (Math.floor(i / 2) + 1);
      leg.measured_cm = forwardTravelCm(origin.pose, leg.end.pose);
      results.walks.push(leg);
      const status = await api();
      expect(status.local.stream_state).toBe("streaming");
      expect(status.worker.map_instance_id).toBe(warm.worker.map_instance_id);
      expect(agent(status).session_id).toBe(agent(warm).session_id);
      expect(leg.measured_cm * sign).toBeGreaterThan(3);
      expect(leg.end.omitted).toBeGreaterThan(origin.omitted);
      await page.screenshot({ path: output + "/leg-" + (i+1) + ".png" });
      console.log(leg.name, leg.measured_cm.toFixed(1), "cm", "mapped", status.local.integrated_frames);
    }
    await nav("STOP").click();
    await until(state, (s) => !s.armed && !s.vx && s.stop_acknowledged, "final STOP", 6000);
    await world();
    const status = await snapshot("returned");
    expect(agent(status).session_id).toBe(agent(warm).session_id);
    expect(agent(status).depth_seq).toBeGreaterThan(agent(warm).depth_seq);
    expect(agent(status).consecutive_lost).toBe(0);
    expect(status.worker.gaussians).toBeGreaterThan(warm.worker.gaussians);
    const { receipts } = await api("/world-model/stream/receipts");
    verifyUploads(receipts);
    for (const leg of results.walks) pairMotion(leg, observer.samples, receipts, status.worker);
    evidence("walks", results.walks);
    const sent = readFileSync(output + "/wire.jsonl", "utf8").trim().split("\n").map(JSON.parse)
      .filter((e) => e.event === "framesent");
    expect(sent.filter((e) => e.type === "arm")).toHaveLength(1);
    expect(sent.filter((e) => e.type === "release")).toHaveLength(4);
    for (const e of sent.filter((e) => e.type === "drive")) {
      expect(results.walks.some((w) => w.start <= e.at && e.at <= w.up + 2)).toBe(true);
    }
  } finally {
    await observer.close();
  }
}
