import { execFile, spawn } from "node:child_process";
import { createWriteStream } from "node:fs";
import { readFile } from "node:fs/promises";
import { createInterface } from "node:readline";
import { finished } from "node:stream/promises";
import { promisify } from "node:util";
import { artifacts, env } from "../../../support/browser.mjs";

const alphaProfile = async () =>
  JSON.parse(await readFile(`${env.SCOUT_FLEET_PROFILES}/alpha/profile.json`, "utf8"));

function composeAlpha() {
  const project = env.SCOUT_FLEET_PROJECT;
  const settings = env.SCOUT_FLEET_PROFILES;
  if (!/^acceptance-fleet-[a-z0-9]+$/.test(project ?? "") || !settings) {
    throw Error("A disposable Fleet Alpha service is required.");
  }
  return [
    "compose", "-p", `${project}-alpha`,
    "-f", "deployment/simulation/compose.yaml", "-f", `${settings}/alpha/services.json`,
    "exec", "-T", "gazebo",
  ];
}

const alphaEnv = { env: { ...env, SCOUT_SIMULATOR_NAME: "alpha" } };
const exec = promisify(execFile);

export async function runGazeboCommand(...command) {
  const { stdout } = await exec("docker", [...composeAlpha(), ...command], { ...alphaEnv, timeout: 6500 });
  return stdout;
}

function startGazeboObserver(name, command, args, decode) {
  const child = spawn("docker", [...composeAlpha(), "/bin/bash", "-c", command, name, ...args], alphaEnv);
  const samples = [];
  const output = createWriteStream(`${artifacts}/${name}.jsonl`, { mode: 0o600 });
  const errors = createWriteStream(`${artifacts}/${name}.stderr.log`, { mode: 0o600 });
  child.stdout.pipe(output);
  child.stderr.pipe(errors);
  const errorMessages = [];
  child.on("error", error => errorMessages.push(String(error)));
  child.stdin.on("error", error => errorMessages.push(String(error)));
  createInterface({ input: child.stdout }).on("line", line => {
    try {
      samples.push(decode(JSON.parse(line)));
    } catch (error) {
      errorMessages.push(String(error));
    }
  });
  const status = new Promise(resolve => child.on("close", (code, signal) => resolve({ code, signal })));
  const drained = Promise.allSettled([finished(output), finished(errors)]);
  return {
    samples,
    async close() {
      child.stdin.end();
      const result = await status;
      const streams = await drained;
      return {
        ...result, sample_count: samples.length, errors: errorMessages,
        stream_errors: streams.filter(stream => stream.status === "rejected").map(stream => String(stream.reason)),
      };
    },
  };
}

export async function startGazeboPoseProbe({ withControllers, withFootKinematics }) {
  const script = await readFile(new URL("./gazebo-pose-probe.py", import.meta.url), "utf8");
  const profile = await alphaProfile();
  const args = [script];
  if (withControllers) args.push("--controllers");
  if (withFootKinematics) args.push("--foot-kinematics");
  const probe = startGazeboObserver("gazebo-pose", 'source /opt/ros/noetic/setup.bash && exec python3 -u -c "$@"',
    args, motion => {
      if (motion.source !== "gazebo_model_states_world_diagnostic_only" || motion.model !== profile.diagnostic_model_name)
        throw Error("Unexpected model state source.");
      return {
        receivedAtMs: motion.received_unix_ns / 1_000_000,
        pose: motion.pose, twist: motion.twist, timestampBasis: motion.timestamp_basis,
        jointFeedback: motion.joint_feedback,
        controllerFeedback: motion.controller_feedback,
        footKinematics: motion.foot_kinematics,
      };
    });
  return { ...probe, jointToleranceRad: profile.joint_ready_tolerance_rad };
}

export async function startContactProbe({ scoped = false, obstacles = [] } = {}) {
  const profile = await alphaProfile();
  const args = [profile.diagnostic_model_name];
  if (scoped) args.push("--scoped-contacts");
  if (obstacles.length) {
    if (!scoped) args.push("--global-contacts");
    args.push(...obstacles);
  }
  const name = obstacles.length ? `gazebo-contacts-${scoped ? "scoped" : "global"}` : "gazebo-contacts";
  return startGazeboObserver(name, 'exec /session/gazebo-contact-observer "$@"',
    args, sample => {
      if (!Number.isFinite(sample.received_unix_ns) || !Number.isFinite(sample.sim_stamp_ns) || !Array.isArray(sample.pairs))
        throw Error("Invalid native contact snapshot.");
      return { ...sample, receivedAtMs: sample.received_unix_ns / 1_000_000 };
    });
}

export async function startCameraClockProbe() {
  const script = await readFile(new URL("./gazebo-camera-clock-probe.py", import.meta.url), "utf8");
  return startGazeboObserver("gazebo-camera-clock", 'source /opt/ros/noetic/setup.bash && exec python3 -u -c "$1"',
    [script], sample => {
      if (sample.clock_basis !== "gazebo_render_callback_wall_clock" ||
          !Number.isSafeInteger(sample.capture_sequence) || !Number.isSafeInteger(sample.sim_stamp_ns) ||
          !Number.isFinite(sample.capture_unix_ns) || !Number.isFinite(sample.received_unix_ns)) {
        throw Error("Invalid native camera capture-clock sample.");
      }
      return sample;
    });
}

export async function startWorldPoseProbe() {
  const profile = await alphaProfile();
  return startGazeboObserver("gazebo-world-pose", 'exec /session/gazebo-contact-observer "$1" --world-pose',
    [profile.diagnostic_model_name], sample => {
      if (sample.model !== profile.diagnostic_model_name || !sample.model_id ||
          !Number.isFinite(sample.sim_stamp_ns) || !Number.isFinite(sample.received_unix_ns) ||
          ![sample.pose.x_m, sample.pose.y_m, sample.pose.z_m].every(Number.isFinite)) {
        throw Error("Invalid stamped Gazebo world pose.");
      }
      return sample;
    });
}

export async function startWorldClockProbe() {
  const profile = await alphaProfile();
  return startGazeboObserver("gazebo-world-clock", 'exec /session/gazebo-contact-observer "$1" --world-clock',
    [profile.diagnostic_model_name], sample => {
      if (!Number.isSafeInteger(sample.sim_stamp_ns) || !Number.isSafeInteger(sample.world_real_ns) ||
          !Number.isFinite(sample.received_unix_ns) || !Number.isSafeInteger(sample.iterations) ||
          typeof sample.paused !== "boolean") {
        throw Error("Invalid native world-clock sample.");
      }
      return sample;
    });
}
