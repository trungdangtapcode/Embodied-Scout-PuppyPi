import { readFileSync } from "node:fs";
import { join } from "node:path";
import { nativeEndpointPassed } from "../gazebo-stop-evidence.mjs";
import { measureNativeStopWindow, stopWindowMs } from "../../../support/measured-motion.mjs";

const [run, stopLabel = "Explicit Stop: motion around adapter ACK"] = process.argv.slice(2);
if (!run) throw Error("Provide a hosted drive-loss artifact directory and optionally a Stop label.");
const read = name => readFileSync(join(run, name), "utf8");
const stage = JSON.parse(read("drive-loss-results.json")).stages
  .find(record => record.name === stopLabel && record.native_pose_window);
if (!stage) throw Error(`No measured Stop named ${stopLabel}`);
const ack = stage.native_pose_window.acknowledged_at;
const clock = Date.parse(ack);
const poses = read("gazebo-pose.jsonl").trim().split("\n").map(line => {
  const sample = JSON.parse(line);
  return { pose: sample.pose, receivedAtMs: sample.received_unix_ns / 1e6 };
});

const cases = [
  ["intact", null],
  ["missing_ack_bracket", 0],
  ["missing_middle", stopWindowMs / 2],
  ["missing_cutoff_bracket", stopWindowMs],
].map(([scenario, center]) => {
  // Reuse real samples without synthesizing a later position or timestamp.
  const retained = center === null ? poses : poses.filter(
    sample => Math.abs(sample.receivedAtMs - clock - center) > 90,
  );
  const window = measureNativeStopWindow(retained, ack);
  return { scenario, discarded: poses.length - retained.length, passed: nativeEndpointPassed(window), window };
});
console.log(JSON.stringify({ run, stop_label: stopLabel, cases }, null, 2));
if (!cases[0].window.coverage_complete ||
    cases.slice(1).some(record => !record.discarded || record.window.coverage_complete)) {
  process.exitCode = 1;
}
