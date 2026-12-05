import { execFile } from "node:child_process";
import { createHash } from "node:crypto";
import { join } from "node:path";
import { promisify } from "node:util";
import { adminUrl, artifacts, button, credential, env, expect, fleetComposeArgs, launchBrowser, operatorUrl, request } from "../../support/browser.mjs";
import { forwardTravelCm, planarDistanceCm } from "../../support/measured-motion.mjs";
import { writeFleetReport } from "../../support/report.mjs";
import { startGazeboPoseProbe } from "../drive/probes/gazebo-observer.mjs";

const project = env.SCOUT_FLEET_PROJECT;
if (!/^acceptance-fleet-[a-z0-9]+$/.test(project ?? "")) throw Error("Expected a disposable Fleet project.");
const mode = process.argv[2] ?? "graceful";
if (!["graceful", "crash"].includes(mode)) throw Error("Expected graceful or crash restart mode.");
const crash = mode === "crash";
const docker = (...args) => promisify(execFile)("docker", args, { timeout: 35000 });
const compose = (...args) => docker(...fleetComposeArgs(...args));
const browser = await launchBrowser("chromium");
const viewport = { width: 1200, height: 720 };
const operator = await browser.newContext({ viewport });
const page = await operator.newPage();
const office = await browser.newPage({ viewport });
const endpoint = (path, robot = "alpha") => `${operatorUrl}/api/robots/${robot}${path}`;
const picker = page.getByRole("combobox", { name: "Select robot" });
const arm = button(page, "Arm controls");
const forward = button(page, "Forward");
const code = page.getByLabel("Pairing code");
const sdk = state => state.simulation.backend_status.latest_sdk_target;
const stream = state => state.camera.frame_id.split(":")[0];
const report = { mode, stages: [] };
const save = () => writeFleetReport(join(artifacts, "scout-restart.json"), report);
const shot = name => page.screenshot({ path: join(artifacts, name + ".png") });
const adminSession = adminUrl + "/api/session";
const alphaModules = adminUrl + "/api/fleet/robots/alpha/modules";
const modulePane = office.getByRole("region", { name: "Module inventory" });
const moduleError = modulePane.getByText("Module status could not be refreshed.");
let probe;
let oldRequests;
let step = "pair Operator and Admin, then start Alpha recording";

async function get(path, robot) {
  const reply = await operator.request.get(endpoint(path, robot), { timeout: 2500 });
  try {
    expect(reply.status()).toBe(200);
    return await reply.json();
  } finally {
    await reply.dispose();
  }
}
async function status(client, url) {
  const reply = await client.get(url, { timeout: 2500 });
  try {
    return reply.status();
  } finally {
    await reply.dispose();
  }
}
async function frameDigest(id) {
  const reply = await operator.request.get(endpoint(`/recordings/${id}/frames/0`));
  try {
    expect(reply.status()).toBe(200);
    return createHash("sha256").update(await reply.body()).digest("hex");
  } finally {
    await reply.dispose();
  }
}
async function selectAlpha() {
  await expect(picker).toHaveValue("");
  await picker.selectOption("alpha");
  await page.waitForURL(operatorUrl + "/robots/alpha");
  await button(page, "Drive").click();
  await expect(arm).toBeEnabled();
}
async function holdForward() {
  const before = await get("/state");
  await arm.click();
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  let motion;
  await expect.poll(async () => {
    const current = await get("/state");
    const measured = current.telemetry.measured_pose;
    if (measured?.fresh && current.control.command.vx_cm_s > 0 && sdk(current).command_count > sdk(before).command_count) {
      motion = { signed_forward_cm: forwardTravelCm(before.telemetry.measured_pose.pose, measured.pose), sdk: sdk(current) };
    }
    return motion?.signed_forward_cm ?? 0;
  }, { intervals: [40, 65, 100], timeout: 3000 }).toBeGreaterThan(1);
  return motion;
}
async function record(details) {
  report.stages.push({ step, ...details });
  await save();
}

try {
  await office.goto(adminUrl);
  await office.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(office, "Open administration").click();
  const alphaCard = office.getByRole("article", { name: "PuppyPi Alpha" });
  await expect(alphaCard.getByRole("status")).toHaveText("Ready");
  await button(alphaCard, "Modules").click();
  await expect(modulePane.getByText("psutil and MCAP")).toBeVisible();
  await page.bringToFront();
  await page.goto(operatorUrl);
  const originalCode = credential("scout", "pairing-code.txt");
  await code.fill(originalCode);
  await code.press("Enter");
  let closedAt;
  page.on("websocket", socket => {
    if (socket.url().endsWith("/api/robots/alpha/live")) socket.on("close", () => { closedAt ??= Date.now(); });
  });
  await selectAlpha();
  const oldCookie = (await operator.cookies(operatorUrl)).find(cookie => cookie.name === "puppypi_session");
  expect(oldCookie?.value).toBeTruthy();
  oldRequests = await request.newContext({ extraHTTPHeaders: { Cookie: `${oldCookie.name}=${oldCookie.value}` } });
  await button(page, "Camera tools").click();
  const receipt = page.waitForResponse(r => r.url() === endpoint("/recordings") && r.request().method() === "POST");
  await button(page.getByRole("dialog", { name: "Camera tools" }), "Record session").click();
  const created = await receipt;
  expect(created.status()).toBe(201);
  const { id } = await created.json();
  await page.keyboard.press("Escape");
  const detail = () => get(`/recordings/${id}`);
  await expect.poll(async () => (await detail()).samples.length).toBeGreaterThan(1);
  const saved = (await detail()).samples[0].frame_id;
  const sha256 = await frameDigest(id);
  const [alpha, bravo, charlie] = await Promise.all([get("/state"), get("/state", "bravo"), get("/state", "charlie")]);
  await record({ recording: id, first_frame: saved, sha256 });

  step = "stop Scout while Forward is held and observe Alpha independently";
  probe = await startGazeboPoseProbe({});
  await expect.poll(() => probe.samples.length).toBeGreaterThan(2);
  const movement = await holdForward();
  const requestedAt = Date.now();
  const container = (await compose("ps", "-q", "scout")).stdout.trim();
  expect(container).toMatch(/^[a-f0-9]{12,64}$/);
  await compose(...(crash ? ["kill", "--signal", "SIGKILL", "scout"] : ["stop", "scout"]));
  const offlineAt = Date.now();
  const exit = JSON.parse((await docker("inspect", "--format", "{{json .State}}", container)).stdout);
  expect(exit.Running).toBe(false);
  expect(exit.ExitCode).toBe(crash ? 137 : 0);
  await expect.poll(() => closedAt).toBeTruthy();
  await expect(arm).toBeDisabled();
  expect(await status(office.request, adminSession)).toBe(200);
  expect(await status(office.request, alphaModules)).toBe(503);
  await expect(moduleError).toBeVisible();
  await office.screenshot({ path: join(artifacts, "scout-admin-unavailable.png") });
  const observeFrom = crash ? offlineAt + 500 : offlineAt;
  await expect.poll(() => probe.samples.at(-1)?.receivedAtMs).toBeGreaterThan(observeFrom + 500);
  const offlineSamples = probe.samples.filter(sample => sample.receivedAtMs >= observeFrom);
  const offlinePeak = Math.max(...offlineSamples.map(sample => planarDistanceCm(offlineSamples[0].pose, sample.pose)));
  await record({ movement, requestedAt, closedAt, offlineAt, observeFrom, exit_code: exit.ExitCode,
    offline_sample_count: offlineSamples.length, offline_peak_cm: offlinePeak });
  expect(offlinePeak).toBeLessThanOrEqual(1);
  await shot("scout-offline");

  step = "restart Scout and re-pair the same browser without restoring the previous input";
  await compose("up", "-d", "--wait", "--wait-timeout", "25", "scout");
  expect(await status(oldRequests, operatorUrl + "/api/session")).toBe(401);
  expect(await status(office.request, adminSession)).toBe(200);
  await expect.poll(() => status(office.request, alphaModules)).toBe(200);
  await expect(moduleError).toHaveCount(0);
  await expect(modulePane.getByText("psutil and MCAP")).toBeVisible();
  await expect(code).toBeVisible({ timeout: 12000 });
  await expect(forward).toHaveCount(0);
  await shot("scout-repair");
  await page.mouse.up();
  const freshCode = credential("scout", "pairing-code.txt");
  expect(freshCode !== originalCode).toBe(true);
  await code.fill(freshCode);
  await code.press("Enter");
  await selectAlpha();
  const recovered = await get("/state");
  expect(recovered.control.armed).toBe(false);
  expect(recovered.control.command.vx_cm_s).toBe(0);
  expect(stream(recovered)).toBe(stream(alpha));
  expect(sdk(recovered).session).toBe(sdk(alpha).session);
  expect(sdk(recovered).stop_count).toBeGreaterThan(movement.sdk.stop_count);
  const peers = [];
  for (const [robot, original] of [["bravo", bravo], ["charlie", charlie]]) {
    const current = await get("/state", robot);
    expect(stream(current)).toBe(stream(original));
    expect(current.camera.frame_id).not.toBe(original.camera.frame_id);
    expect(sdk(current).command_count).toBe(sdk(original).command_count);
    peers.push({ robot, before: original.camera.frame_id, after: current.camera.frame_id, command_count: sdk(current).command_count });
  }
  await record({ old_session_status: 401, admin_session_status: 200, stream: stream(recovered), sdk: sdk(recovered), peers });

  step = "reopen the original recording and then verify a new explicit Drive cycle";
  const restored = await detail();
  await record({ id, status: restored.status, reason: restored.reason, sample_count: restored.samples.length });
  expect(restored.status).toBe(crash ? "interrupted" : "completed");
  expect(restored.reason).toBe(crash ? "host_restart" : "host_shutdown");
  expect(restored.samples[0].frame_id).toBe(saved);
  expect(await frameDigest(id)).toBe(sha256);
  await button(page, "Replay").click();
  await expect.poll(() => page.getByAltText("Recorded source frame").evaluate(img => img.naturalWidth)).toBeGreaterThan(0);
  await shot("scout-replay-restored");
  expect(sdk(await get("/state")).command_count).toBe(sdk(recovered).command_count);
  await button(page, "Drive").click();
  const resumed = await holdForward();
  await page.mouse.up();
  await button(page, "STOP").click();
  await expect.poll(async () => {
    const state = await get("/state");
    return !state.control.armed && state.control.stop_acknowledged && sdk(state).stop_count > resumed.sdk.stop_count;
  }).toBe(true);
  await record({ resumed, original_sha256: sha256 });
} catch (error) {
  report.failure = { step, message: String(error) };
  await shot("scout-restart-failure").catch(() => {});
  throw error;
} finally {
  await page.mouse.up().catch(() => {});
  if (probe) {
    report.pose_probe = await probe.close();
    if (report.pose_probe.code !== 0 || report.pose_probe.errors.length || report.pose_probe.stream_errors.length) {
      process.exitCode = 1;
    }
  }
  await save();
  await oldRequests?.dispose();
  await browser.close();
}
