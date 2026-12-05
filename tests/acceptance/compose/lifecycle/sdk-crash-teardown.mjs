import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { lstat, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { chromium, expect } from "../../../../web/node_modules/@playwright/test/index.mjs";
import { artifacts, button, credential, env, operator, simulator } from "../browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1200, height: 720 } });
page.setDefaultTimeout(6000);
const report = { stages: [] };
const save = () => writeFile(join(artifacts, "sdk-crash-teardown.json"), JSON.stringify(report, null, 2) + "\n");
const socket = join(env.SCOUT_SIMULATOR_DIR, "vendor-sdk.sock");
const arm = button(page, "Arm controls");

async function read(path, decode) {
  const response = await page.request.get(operator + path, { timeout: 4500 });
  try {
    expect(response.status()).toBe(200);
    return await decode(response);
  } finally {
    await response.dispose();
  }
}

const state = () => read("/api/state", response => response.json());
const digest = id => read(`/api/recordings/${id}/frames/0`, async response => {
  expect(response.headers()["content-type"]).toBe("image/jpeg");
  return createHash("sha256").update(await response.body()).digest("hex");
});

let step = "capture while the original SDK and Gazebo are live";
try {
  await page.goto(operator);
  await page.getByLabel("Pairing code").fill(credential("pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await button(page, "Drive").click();
  await expect(arm).toBeEnabled();
  const before = await state();
  expect(before.simulation.backend_status.callback).toBe("VelocityAutogaitFun");
  expect(before.control.armed).toBe(false);
  await button(page, "Camera tools").click();
  const tools = page.getByRole("dialog", { name: "Camera tools", exact: true });
  const captureReply = page.waitForResponse(response => response.url() === operator + "/api/captures"
    && response.request().method() === "POST");
  await button(tools, "Capture").click();
  const accepted = await captureReply;
  expect(accepted.status()).toBe(201);
  const capture = await accepted.json();
  const jpegSha256 = await digest(capture.id);
  await expect(tools).toBeHidden();
  const [source] = before.camera.frame_id.split(":");
  report.stages.push({ step, capture, jpegSha256, source });
  await save();

  step = "check the real SDK lock prevents socket cleanup while the service is live";
  const liveCleanup = spawnSync("python3", ["-c", [
    "from pathlib import Path",
    "import sys",
    "from deployment.simulation.sdk_socket import reclaim_sdk_socket",
    "try:",
    "    reclaim_sdk_socket(Path(sys.argv[1]))",
    "except RuntimeError as error:",
    "    sys.exit(str(error))",
  ].join("\n"), env.SCOUT_SIMULATOR_DIR], { encoding: "utf8", timeout: 6000 });
  expect(liveCleanup.status).toBe(1);
  expect(liveCleanup.stderr).toContain("The SDK still owns its socket");
  expect((await lstat(socket)).isSocket()).toBe(true);
  await expect(arm).toBeEnabled();
  report.stages.push({ step, liveSocketPreserved: true });
  await save();

  step = "kill SDK and leave the failed simulator for ordinary teardown";
  simulator("kill", "-s", "SIGKILL", "sdk");
  let fault;
  await expect.poll(async () => {
    fault = await state();
    return fault.simulation.fault;
  }, { timeout: 12000 }).toContain("ORIGINAL_SDK_FAILED");
  await expect(arm).toBeDisabled();
  await expect(page.getByRole("alert", { name: "Simulation control fault" })).toBeVisible();
  expect(fault.control.armed).toBe(false);
  const socketAfterCrash = (await lstat(socket)).isSocket();
  expect(socketAfterCrash).toBe(true);
  const [, faultSequence] = fault.camera.frame_id.split(":");
  await expect.poll(async () => {
    const actual = (await state()).camera;
    const [frameSource, frameSequence] = actual.frame_id.split(":");
    return frameSource === source && actual.fresh && Number(frameSequence) > Number(faultSequence);
  }).toBe(true);
  expect(await digest(capture.id)).toBe(jpegSha256);
  await page.screenshot({ path: join(artifacts, "sdk-crash-before-teardown.png") });
  report.stages.push({ step, socketAfterCrash, fault: fault.simulation.fault, camera: fault.camera.frame_id, jpegSha256 });
  report.status = "PASS";
} catch (error) {
  report.status = "FAIL";
  report.failure = { step, message: String(error) };
  await page.screenshot({ path: join(artifacts, "sdk-crash-failure.png") }).catch(() => {});
  throw error;
} finally {
  await save();
  await browser.close();
}
