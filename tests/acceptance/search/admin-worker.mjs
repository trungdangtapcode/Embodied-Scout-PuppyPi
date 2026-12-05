import { access, readFile, writeFile } from "node:fs/promises";
import { chromium, expect } from "../../../web/node_modules/@playwright/test/index.mjs";

const [base, adminUrl, output, references] = process.argv.slice(2);
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const viewport = { width: 1390, height: 910 };
const operator = await browser.newPage({ viewport });
const admin = await browser.newPage({ viewport });
const row = admin.locator(".module-row").filter({ hasText: "Station search" });
const workerStatus = row.locator(".module-runtime");
const button = (page, name) => page.getByRole("button", { name, exact: true });
const start = button(operator, "Start station search");
const report = { stages: [] };
const save = () => writeFile(output + "/admin-search.json", JSON.stringify(report, null, 2) + "\n");
let step = "pair and enroll the authored target through Scout";

async function read(pending) {
  const response = await pending;
  try {
    expect(response.ok(), await response.text()).toBe(true);
    return await response.json();
  } finally {
    await response.dispose?.();
  }
}

const api = path => read(operator.request.get(base + "/api/" + path));
const search = () => api("search");
const state = () => api("state");
const timing = () => api("timing");
const moving = command => [
  command.vx_cm_s, command.vy_cm_s, command.yaw_rate_rad_s,
].some(value => value !== 0);
const exited = pid => access("/proc/" + pid).then(() => false, () => true);

async function adminAction(action) {
  const receipt = admin.waitForResponse(reply => reply.request().method() === "POST" &&
    reply.url() === adminUrl + "/api/modules/search/" + action, { timeout: 20000 });
  await button(row, action === "start" ? "Start worker" : "Stop worker").click();
  return read(receipt);
}

async function startWorker() {
  const inventory = await adminAction("start");
  const pid = inventory.modules.find(entry => entry.id === "search").management.pid;
  await expect(workerStatus).toHaveText("Ready", { timeout: 35000 });
  const worker = (await search()).worker;
  expect(worker).toMatchObject({ pid, alive: true });
  const status = await readFile(`/proc/${pid}/status`, "utf8");
  expect(status.match(/^PPid:\s+(\d+)$/m)?.[1]).toBe(process.env.SCOUT_SEARCH_TEST_HOST_PID);
  const command = (await readFile(`/proc/${pid}/cmdline`, "utf8")).split("\0");
  expect(command[0]).toContain("/.venv-vision/bin/python");
  expect(command).toContain("teach_and_find.search.worker");
  await expect(start).toBeEnabled();
  return worker;
}

async function startSearch() {
  const queued = operator.waitForResponse(reply => reply.request().method() === "POST" &&
    reply.url() === base + "/api/search");
  await start.click();
  return read(queued);
}

try {
  await operator.goto(base);
  await operator.getByLabel("Pairing code").fill((await readFile(output + "/credentials/pairing-code.txt", "utf8")).trim());
  await button(operator, "Open Field Console").click();
  await button(operator, "Memory").click();
  const [reference] = JSON.parse(await readFile(references + "/enrollment.json", "utf8"));
  await button(operator, "Upload references").click();
  await operator.getByLabel("Object name", { exact: true }).fill(reference.name);
  await operator.locator("input[type=file]").setInputFiles(reference.files.map(file => references + "/" + file));
  await button(operator, "Save to library").click();
  await expect(operator.getByRole("heading", { name: reference.name, exact: true })).toBeVisible();
  const object = (await api("objects")).find(item => item.name === reference.name);
  await button(operator, "Missions").click();
  await button(operator, "Station search").click();
  await operator.getByRole("combobox", { name: "Search target" }).selectOption(object.id);
  await expect(start).toBeDisabled();

  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill((await readFile(output + "/credentials/admin-access-code.txt", "utf8")).trim());
  await button(admin, "Open administration").click();
  await row.locator("summary").click();
  await expect(workerStatus).toHaveText("Off");
  await expect(button(row, "Copy command")).toHaveCount(0);

  step = "start actual Search and stop its active motion from Admin";
  const worker = await startWorker();
  const before = await timing();
  const first = await startSearch();
  await expect.poll(async () => moving((await state()).control.command), { timeout: 60000 }).toBe(true);
  const motion = await state();
  await adminAction("stop");
  await expect(workerStatus).toHaveText("Off");
  await expect.poll(() => exited(worker.pid)).toBe(true);
  const observedStop = await state();
  expect(observedStop.control).toMatchObject({ armed: false, stop_acknowledged: true });
  expect(observedStop.control.last_ack_at).toBeTruthy();
  expect(moving(observedStop.control.command)).toBe(false);
  const stopStart = await timing();
  const samples = [];
  for (let index = 0; index < 25; index += 1) {
    const sample = await state();
    expect(sample.control.armed).toBe(false);
    expect(sample.control.stop_acknowledged).toBe(true);
    expect(moving(sample.control.command)).toBe(false);
    samples.push(sample.camera.frame_id);
    await operator.waitForTimeout(200);
  }
  const stopEnd = await timing();
  expect(new Set(samples).size).toBeGreaterThan(3);
  const interrupted = await api("search/" + first.id + "?export=true");
  expect(interrupted.status).toBe("interrupted");
  expect((await search()).sightings).toHaveLength(0);
  await expect(start).toBeDisabled();
  report.stages.push({ step, worker, before, motion, first: first.id, interrupted: interrupted.status,
    observedStop, stopStart, stopEnd, cameraFrames: samples });
  await save();
  await admin.screenshot({ path: output + "/search-worker-off.png" });

  step = "restart and explicitly start a fresh Search with original inference";
  const restarted = await startWorker();
  expect(restarted.pid).not.toBe(worker.pid);
  const earlier = await search();
  expect(earlier.runs.map(run => run.id)).toEqual([first.id]);
  const fresh = await startSearch();
  expect(fresh.id).not.toBe(first.id);
  await expect.poll(async () => (await search()).runs.find(run => run.id === fresh.id)?.status,
    { intervals: [500, 1000], timeout: 200000 }).toMatch(/^(completed|failed|inconclusive)$/);
  const completed = await api("search/" + fresh.id + "?export=true");
  expect(completed.views.length).toBeGreaterThan(0);
  expect(completed.views.some(view => Object.values(view.vision.provenance.executed_upstream_calls)
    .some(calls => calls > 0))).toBe(true);
  expect((await api("search/" + first.id + "?export=true")).status).toBe("interrupted");
  expect((await search()).sightings).toHaveLength(0);
  report.stages.push({ step, restarted, completed });
  await save();
  await operator.screenshot({ path: output + "/search-result.png" });
  await adminAction("stop");
  await expect.poll(() => exited(restarted.pid)).toBe(true);
} catch (error) {
  report.failure = { step, error: String(error) };
  await operator.screenshot({ path: output + "/operator-failure.png" }).catch(() => {});
  await admin.screenshot({ path: output + "/admin-failure.png" }).catch(() => {});
  throw error;
} finally {
  await save();
  await browser.close();
}
