import { access, readFile, writeFile } from "node:fs/promises";
import { performance } from "node:perf_hooks";
import { chromium, expect } from "../../../web/node_modules/@playwright/test/index.mjs";

const [base, adminUrl, output, references] = process.argv.slice(2);
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const viewport = { width: 1390, height: 910 };
const operator = await browser.newPage({ viewport });
const admin = await browser.newPage({ viewport });
const row = admin.locator(".module-row").filter({ hasText: "Object comparison" });
const workerStatus = row.locator(".module-runtime");
const panel = operator.getByRole("region", { name: "Learned visual perception", exact: true });
const button = (page, name) => page.getByRole("button", { name, exact: true });
const analyze = button(panel, "Analyze camera window");
const report = { browser: browser.version(), viewport, operator: base, admin: adminUrl, journeys: {} };
let step = "pair both browsers and enroll references";

await operator.addInitScript(() => {
  window.scoutPaints = [];
  window.addEventListener("puppypi-camera-painted", event => {
    window.scoutPaints.push(event.detail.frame_id);
    if (window.scoutPaints.length > 100) window.scoutPaints.shift();
  });
});

async function read(pending) {
  const response = await pending;
  try {
    expect(response.ok(), await response.text()).toBe(true);
    return await response.json();
  } finally {
    await response.dispose?.();
  }
}

const sealed = file => readFile(output + "/credentials/" + file, "utf8").then(value => value.trim());
const api = path => read(operator.request.get(base + "/api/" + path));
const job = id => api("vision/jobs/" + id);
const exited = pid => access("/proc/" + pid).then(() => false, () => true);
const painted = () => operator.evaluate(() => window.scoutPaints.at(-1));
const cameraAdvances = async (source) => {
  await expect.poll(painted, { timeout: 10000 }).not.toBe(source);
  const status = await api("state");
  expect(status.control).toMatchObject({
    armed: false,
    command: { vx_cm_s: 0, vy_cm_s: 0, yaw_rate_rad_s: 0 },
  });
  return status.camera.frame_id;
};

async function adminAction(action, module = "vision", target = row) {
  const response = admin.waitForResponse(reply => reply.request().method() === "POST" &&
    reply.url() === adminUrl + "/api/modules/" + module + "/" + action, { timeout: 18000 });
  await button(target, action === "start" ? "Start worker" : "Stop worker").click();
  return read(response);
}

async function startWorker() {
  const inventory = await adminAction("start");
  const pid = inventory.modules.find(entry => entry.id === "vision").management.pid;
  expect(pid).toBeGreaterThan(0);
  await expect(workerStatus).toHaveText("Ready", { timeout: 25000 });
  const worker = (await api("vision")).worker;
  expect(worker).toMatchObject({ pid, alive: true });
  const status = await readFile(`/proc/${pid}/status`, "utf8");
  expect(status.match(/^PPid:\s+(\d+)$/m)?.[1]).toBe(process.env.SCOUT_VISION_TEST_HOST_PID);
  const command = (await readFile(`/proc/${pid}/cmdline`, "utf8")).split("\0");
  expect(command[0]).toContain("/.venv-vision/bin/python");
  expect(command).toContain("teach_and_find.inference.vision.worker");
  await expect(analyze).toBeEnabled({ timeout: 10000 });
  return worker;
}

async function submit() {
  const response = operator.waitForResponse(reply => reply.request().method() === "POST" &&
    reply.url() === base + "/api/vision/jobs");
  await analyze.click();
  const admission = await response;
  const source = admission.request().postDataJSON().frame_id;
  expect(await operator.evaluate(id => window.scoutPaints.includes(id), source)).toBe(true);
  return { source, ...await read(admission) };
}

async function modelRunning(id) {
  await expect.poll(async () => {
    const current = await job(id);
    return current.status === "running" && current.steps.some(entry => entry.stage === "model_loaded");
  }, { timeout: 60000, intervals: [100, 150, 150, 200] }).toBe(true);
}

async function openCompare() {
  await button(operator, "Observe").click();
  await button(operator, "Compare objects").click();
}

try {
  await operator.goto(base);
  await operator.getByLabel("Pairing code").fill(await sealed("pairing-code.txt"));
  await button(operator, "Open Field Console").click();
  await button(operator, "Memory").click();
  const [reference] = JSON.parse(await readFile(references + "/enrollment.json", "utf8"));
  await button(operator, "Upload references").click();
  await operator.getByLabel("Object name", { exact: true }).fill(reference.name);
  await operator.locator("input[type=file]").setInputFiles(reference.files.map(file => references + "/" + file));
  await button(operator, "Save to library").click();
  await expect(operator.getByRole("heading", { name: reference.name, exact: true })).toBeVisible();
  await openCompare();
  await panel.getByRole("checkbox").first().check();
  await expect.poll(painted, { timeout: 10000 }).toBeTruthy();
  await expect(analyze).toBeDisabled();
  await expect(panel.getByText("Vision worker unavailable", { exact: true })).toBeVisible();
  const object = (await api("objects")).find(item => item.name === reference.name);
  const rejected = await operator.request.post(base + "/api/vision/jobs", {
    headers: { Origin: base },
    data: { frame_id: await painted(), object_ids: [object.id], request_key: "worker-off-charter" },
  });
  expect(rejected.ok()).toBe(false);
  expect((await rejected.json()).error.code).toBe("VISION_WORKER_UNAVAILABLE");
  expect((await api("vision")).jobs).toEqual([]);
  report.journeys.off = { rejectedStatus: rejected.status() };

  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(await sealed("admin-access-code.txt"));
  await button(admin, "Open administration").click();
  await row.locator("summary").click();
  await expect(workerStatus).toHaveText("Off");
  await expect(button(row, "Copy command")).toHaveCount(0);
  await admin.screenshot({ path: output + "/admin-off.png" });

  step = "stop a real model job through Admin";
  const firstWorker = await startWorker();
  const first = await submit();
  await modelRunning(first.id);
  const beforeStop = await job(first.id);
  const cameraBeforeStop = await painted();
  const stopStarted = performance.now();
  await adminAction("stop");
  const stopMs = performance.now() - stopStarted;
  await expect(workerStatus).toHaveText("Off");
  await expect.poll(() => exited(firstWorker.pid)).toBe(true);
  const interrupted = await job(first.id);
  expect(interrupted).toMatchObject({ status: "interrupted", result: null, error_code: "WORKER_INTERRUPTED" });
  await expect(analyze).toBeDisabled();
  await expect(panel.getByRole("alert")).toContainText("WORKER_INTERRUPTED");
  report.journeys.stop = { firstWorker, beforeStop, interrupted, stopMs,
    cameraBeforeStop, cameraAfterStop: await cameraAdvances(cameraBeforeStop) };
  await operator.screenshot({ path: output + "/operator-interrupted.png" });

  step = "switch the CPU slot to Station Search and back";
  const searchRow = admin.locator(".module-row").filter({ hasText: "Station search" });
  await searchRow.locator("summary").click();
  await adminAction("start", "search", searchRow);
  await expect(searchRow.locator(".module-runtime")).toHaveText("Ready", { timeout: 40000 });
  const searchWorker = (await api("search")).worker;
  expect(searchWorker.alive).toBe(true);
  await expect(analyze).toBeDisabled();
  await adminAction("stop", "search", searchRow);
  await expect.poll(() => exited(searchWorker.pid)).toBe(true);
  await expect(searchRow.locator(".module-runtime")).toHaveText("Off");
  report.journeys.switch = { searchWorker };

  step = "restart and complete actual original inference";
  const secondWorker = await startWorker();
  expect(secondWorker.pid).not.toBe(firstWorker.pid);
  const second = await submit();
  await expect.poll(async () => (await job(second.id)).status, { timeout: 130000 }).toBe("succeeded");
  const completed = await job(second.id);
  expect(completed.result.frames.at(-1).frame_id).toBe(second.source);
  const calls = completed.result.provenance.executed_upstream_calls;
  expect(Object.keys(calls).map(path => path.split(":").at(-1))).toEqual(expect.arrayContaining([
    "DinoVisionTransformer.forward", "Model.predict", "BYTETracker.update",
  ]));
  expect(completed.result.outcome).toBe("execution_completed_quality_not_certified");
  await expect(panel.getByText("Run status: Executed / quality unverified", { exact: true })).toBeVisible();
  await expect(panel.getByRole("img", { name: "Model detections on saved camera image" })).toBeVisible();
  await operator.screenshot({ path: output + "/operator-result.png" });
  await operator.reload();
  if (!(await panel.isVisible())) await openCompare();
  await expect(panel.getByText("Run status: Executed / quality unverified", { exact: true })).toBeVisible();
  expect((await job(first.id)).result).toBeNull();
  report.journeys.restart = { secondWorker, completed };

  step = "cancel original inference as the operator and leave the worker available";
  await panel.getByRole("checkbox").first().check();
  await expect(analyze).toBeEnabled();
  const cancelledRun = await submit();
  await modelRunning(cancelledRun.id);
  const cancellation = operator.waitForResponse(reply => reply.request().method() === "POST" &&
    reply.url() === base + "/api/vision/jobs/" + cancelledRun.id + "/cancel");
  await button(panel, "Cancel vision job").click();
  const cancelled = await read(cancellation);
  expect(cancelled).toMatchObject({ status: "cancelled", result: null });
  await expect(panel.getByText("Run status: cancelled · cancelled", { exact: true })).toBeVisible();
  expect((await api("vision")).worker).toMatchObject({ pid: secondWorker.pid, alive: true });
  report.journeys.cancel = { cancelled };

  step = "kill the active process and recover through the same Admin";
  await expect(analyze).toBeEnabled();
  const third = await submit();
  await modelRunning(third.id);
  const cameraBeforeCrash = await painted();
  process.kill(secondWorker.pid, "SIGKILL");
  await expect(workerStatus).toHaveText("Fault", { timeout: 15000 });
  await expect(analyze).toBeDisabled();
  await expect.poll(() => exited(secondWorker.pid)).toBe(true);
  expect((await job(cancelledRun.id)).result).toBeNull();
  const lost = await job(third.id);
  expect(lost).toMatchObject({ status: "interrupted", result: null, error_code: "WORKER_INTERRUPTED" });
  expect((await api("vision")).worker).toBeNull();
  await admin.screenshot({ path: output + "/admin-crash.png" });
  const cameraAfterCrash = await cameraAdvances(cameraBeforeCrash);
  const worker = await startWorker();
  expect(worker.pid).not.toBe(secondWorker.pid);
  report.journeys.crash = { lost, cameraBeforeCrash, cameraAfterCrash, recovered: worker };
  step = "leave an original model job active for the host shutdown variation";
  const final = await submit();
  await modelRunning(final.id);
  report.lastWorker = worker.pid;
  report.lastJob = final.id;
  report.outcome = "passed";
} catch (error) {
  report.outcome = "failed";
  report.firstDivergence = step;
  report.error = String(error);
  await operator.screenshot({ path: output + "/operator-failure.png" }).catch(() => {});
  await admin.screenshot({ path: output + "/admin-failure.png" }).catch(() => {});
  throw error;
} finally {
  await writeFile(output + "/admin-vision.json", JSON.stringify(report, null, 2) + "\n");
  await browser.close();
}
