import { spawn } from "node:child_process";
import { closeSync, openSync } from "node:fs";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { setTimeout as wait } from "node:timers/promises";
import { chromium, expect } from "../../../web/node_modules/@playwright/test/index.mjs";
import { previewTarget, targetBoxFromEnvironment } from "./target-preview.mjs";

const env = process.env;
const base = env.PUPPYPI_HANDOFF_URL;
const output = env.PUPPYPI_HANDOFF_RUN;
const targetBox = targetBoxFromEnvironment();
if (new URL(base).hostname !== "127.0.0.1" || !output || !env.TEACH_FIND_DATA_DIR) {
  throw new Error("A loopback host and isolated store are required.");
}
await mkdir(output, { recursive: true });
const emptyWeights = output + "/missing-checkpoints";
await mkdir(emptyWeights);
const report = { stages: [], pageErrors: [] };
const save = () => writeFile(output + "/availability.json", JSON.stringify(report, null, 2) + "\n");
const workers = [];
function startWorker(name, weights) {
  const fd = openSync(output + "/" + name + ".log", "wx");
  try {
    const worker = spawn(".venv-tracking/bin/python", ["-m", "teach_and_find.tracking.worker"], {
      stdio: ["ignore", fd, fd],
      env: { ...env, PUPPYPI_TRACKING_WEIGHTS: weights },
    });
    const result = new Promise(resolve => {
      worker.once("exit", (code, signal) => resolve({ code, signal }));
      worker.once("error", error => resolve({ error: error.message }));
    });
    const owned = { worker, result };
    workers.push(owned);
    return owned;
  } finally {
    closeSync(fd);
  }
}

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1200, height: 720 } });
page.on("pageerror", error => report.pageErrors.push(error.message));
const button = name => page.getByRole("button", { name, exact: true });
const select = button("Select target");
const newTarget = button("New target");
const unavailable = page.getByRole("status").filter({ hasText: "Tracking worker unavailable" });
async function read(path) {
  const response = await page.request.get(base + "/api" + path, { timeout: 5000 });
  try {
    expect(response.status()).toBe(200);
    return await response.json();
  } finally {
    await response.dispose();
  }
}
const overview = () => read("/tracking");
const session = id => read("/tracking/sessions/" + id);
const frame = async () => (await read("/state")).camera.frame_id;
const shot = name => page.screenshot({ path: output + "/" + name + ".png" });

async function ready(pid) {
  await expect.poll(async () => {
    const { worker, device, profile_version } = await overview();
    return worker?.pid === pid && worker.alive && device === "cpu" && profile_version === 3;
  }, { timeout: 20000 }).toBe(true);
}

async function preview(name) {
  const ready = await previewTarget(page, base, targetBox, session);
  await shot(name);
  return ready;
}

let step = "observe tracking before a worker is started";
try {
  await page.goto(base);
  await page.getByLabel("Pairing code").fill((await readFile(env.PUPPYPI_HANDOFF_PAIRING_FILE, "utf8")).trim());
  await page.getByLabel("Pairing code").press("Enter");
  await button("Observe").click();
  await button("Track target").click();
  await expect(unavailable).toBeVisible();
  await expect(select).toBeDisabled();
  await expect.poll(frame, { timeout: 20000 }).toMatch(/:\d+$/);
  const initial = await frame();
  await expect.poll(frame).not.toBe(initial);
  report.stages.push({ step, initial, status: await overview() });
  await save();

  step = "start the original worker with no checkpoint available";
  const missing = startWorker("worker-missing-checkpoint", emptyWeights);
  const missingExit = await Promise.race([missing.result, wait(15000, { timeout: true }, { ref: false })]);
  expect(missingExit.code).toBe(1);
  const failed = await overview();
  expect(failed.worker.status).toBe("failed");
  expect(failed.worker.error_json).toContain("Required checkpoint is missing");
  expect(failed.sessions).toHaveLength(0);
  await expect(page.getByRole("alert").filter({ hasText: "TRACKING_WEIGHTS_MISSING" })).toContainText(
    "Required checkpoint is missing",
  );
  await expect(select).toBeDisabled();
  await shot("missing-checkpoint");
  report.stages.push({ step, status: failed, missingExit });
  await save();

  step = "restore checkpoints and request a real SAM preview";
  const present = startWorker("worker-preview", env.PUPPYPI_TRACKING_WEIGHTS);
  await ready(present.worker.pid);
  const first = await preview("preview-before-worker-loss");
  report.stages.push({ step, preview: first, worker: present.worker.pid });
  await save();

  step = "remove the actual worker after preview, before confirmation";
  present.worker.kill("SIGKILL");
  expect(await present.result).toEqual({ code: null, signal: "SIGKILL" });
  await expect(page.getByRole("alert").filter({ hasText: "TRACKING_WORKER_UNAVAILABLE" })).toBeVisible({
    timeout: 13000,
  });
  await expect(button("Track this object")).toHaveCount(0);
  await expect(select).toHaveCount(0);
  await expect(newTarget).toBeDisabled();
  const terminal = await session(first.id);
  expect(terminal.status).toBe("failed");
  expect(terminal.observations).toHaveLength(0);
  await shot("worker-lost");
  await button("Camera").click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  const before = await frame();
  await expect.poll(frame).not.toBe(before);
  report.stages.push({ step, terminal, liveBefore: before, liveAfter: await frame() });
  await save();

  step = "restart explicitly and preview a new anchor in the same browser";
  const replacement = startWorker("worker-replacement", env.PUPPYPI_TRACKING_WEIGHTS);
  await button("Track target").click();
  await ready(replacement.worker.pid);
  await expect(newTarget).toBeEnabled();
  await expect(select).toHaveCount(0);
  await newTarget.click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await expect(select).toBeEnabled();
  await shot("fresh-target-after-worker-restart");
  const second = await preview("preview-after-worker-restart");
  expect(second.id).not.toBe(first.id);
  expect(second.anchor.frame_id).not.toBe(first.anchor.frame_id);
  expect((await session(first.id)).status).toBe("failed");
  await button("Stop tracking").click();
  await expect.poll(async () => (await session(second.id)).status).toBe("stopped");
  expect(report.pageErrors).toHaveLength(0);
  report.stages.push({ step, preview: second, worker: replacement.worker.pid, end: "stopped" });
  await save();
} catch (error) {
  report.failure = { step, message: String(error) };
  await shot("failure").catch(() => {});
  await save();
  throw error;
} finally {
  for (const { worker, result } of workers) {
    if (!worker.kill("SIGTERM")) continue;
    const stopped = await Promise.race([result, wait(5000, null, { ref: false })]);
    if (!stopped) worker.kill("SIGKILL");
    await result;
  }
  await browser.close();
}
