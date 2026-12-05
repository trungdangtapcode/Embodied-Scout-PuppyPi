import { spawn } from "node:child_process";
import { once } from "node:events";
import { access, readdir, readFile, writeFile } from "node:fs/promises";
import { chromium, expect, adminUrl, artifacts, button, credential, env, openWorkspaceTool, operatorUrl } from "../support/browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const viewport = { width: 1190, height: 680 };
const operator = await browser.newPage({ viewport });
const admin = await browser.newPage({ viewport });
const memory = operator.getByRole("region", { name: "Mind Palace memory" });
const row = admin.locator(".module-row").filter({ hasText: "Mind Palace" });
const status = row.locator(".module-runtime");
const modelPath = "/api/robots/alpha/memory";
const report = { mode: process.argv[2], stages: [] };
const noKey = report.mode === "memory-missing-key";
const interrupt = report.mode === "memory-interruption";
const ledger = env.PUPPYPI_MEMORY_BUDGET_FILE;
const owner = Number(env.SCOUT_TEST_REGISTRATION_PID);
const save = () => writeFile(artifacts + "/memory-lifecycle.json", JSON.stringify(report, null, 2) + "\n");
const missing = path => access(path).then(() => false, () => true);
const exited = pid => missing("/proc/" + pid);
let step = "pair Admin and observe original Gazebo sources";
let locker;

async function lockLedger() {
  locker = spawn("python3", ["-c", [
    "import fcntl, sys",
    "with open(sys.argv[1], 'r+') as stream:",
    "    fcntl.flock(stream, fcntl.LOCK_EX)",
    "    print('locked', flush=True)",
    "    sys.stdin.read(1)",
  ].join("\n"), ledger], { stdio: ["pipe", "pipe", "inherit"] });
  const [message] = await once(locker.stdout, "data", { signal: AbortSignal.timeout(5000) });
  expect(message.toString().trim()).toBe("locked");
}

async function ledgerWaiter(pid) {
  const tids = new Set(await readdir(`/proc/${pid}/task`));
  const locks = await readFile("/proc/locks", "utf8");
  return Array.from(locks.matchAll(/->\s+FLOCK\s+ADVISORY\s+WRITE\s+(\d+)/g))
    .some(match => tids.has(match[1]));
}

async function response(request) {
  const result = await request;
  try {
    expect(result.ok(), await result.text()).toBe(true);
    return await result.json();
  } finally {
    await result.dispose?.();
  }
}

const overview = (id = "alpha") =>
  response(operator.request.get(operatorUrl + "/api/robots/" + id + "/memory"));
const state = id => response(operator.request.get(operatorUrl + "/api/robots/" + id + "/state"));
const camera = async id => (await state(id)).camera.frame_id;
const source = frame => frame.split(":")[0];

async function adminAction(action) {
  const receipt = admin.waitForResponse(reply =>
    reply.request().method() === "POST" &&
    reply.url() === adminUrl + "/api/fleet/robots/alpha/modules/memory/" + action);
  await button(row, action === "start" ? "Start worker" : "Stop worker").click();
  return response(receipt);
}

async function startWorker() {
  const inventory = await adminAction("start");
  const { management } = inventory.modules.find(module => module.id === "memory");
  await expect(status).toHaveText("Ready", { timeout: 35000 });
  const worker = (await overview()).worker;
  expect(worker?.alive).toBe(true);
  expect(worker.pid).toBe(management.pid);
  const ownership = await readFile(`/proc/${worker.pid}/status`, "utf8");
  expect(Number(ownership.match(/^PPid:\s+(\d+)$/m)?.[1])).toBe(owner);
  const command = (await readFile(`/proc/${worker.pid}/cmdline`, "utf8")).split("\0");
  expect(command[0]).toContain("/.venv-memory/bin/python");
  expect(command).toContain("teach_and_find.inference.recorded_memory.worker");
  await expect(memory.getByText("Worker online", { exact: true })).toBeVisible();
  return { worker, profile: management.profile };
}

async function captureWhileOff() {
  await memory.getByText("Register a viewpoint", { exact: true }).click();
  await memory.getByLabel("Region name").fill("Fleet observation room");
  await memory.getByLabel("Viewpoint name").fill("Alpha front camera");
  await button(memory, "Save viewpoint").click();
  await expect(memory.getByText("Fleet observation room · Alpha front camera", { exact: true }))
    .toBeAttached();
  await memory.getByText("Create an episode", { exact: true }).click();
  await memory.getByLabel("New episode name").fill("Alpha before worker startup");
  await button(memory, "Create episode").click();
  const receipt = operator.waitForResponse(reply =>
    reply.request().method() === "POST" && reply.url() === operatorUrl + modelPath + "/captures");
  await button(memory, "Capture displayed frame").click();
  const result = await receipt;
  const request = result.request().postDataJSON();
  const queued = await response(result);
  const capture = (await overview()).captures[0];
  expect(queued.status).toBe("queued");
  expect(capture.frame_id).toBe(request.frame_id);
  expect(source(capture.frame_id)).toBe(source(await camera("alpha")));
  expect(capture.image_sha).toMatch(/^[a-f0-9]{64}$/);
  expect((await overview("bravo")).jobs).toHaveLength(0);
  return { queued, capture };
}

try {
  await operator.goto(operatorUrl);
  await operator.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(operator, "Open Field Console").click();
  await operator.getByRole("combobox", { name: "Select robot" }).selectOption("alpha");
  await operator.waitForURL(operatorUrl + "/robots/alpha");
  await button(operator, "Memory").click();
  await openWorkspaceTool(operator, "Room memory");
  await expect(memory.getByText("Worker unavailable", { exact: true })).toBeVisible();
  const frames = await Promise.all(["alpha", "bravo", "charlie"].map(camera));
  expect(new Set(frames.map(source)).size).toBe(3);
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  await button(admin.getByRole("article", { name: "PuppyPi Alpha", exact: true }), "Modules").click();
  await row.locator("summary").click();
  await expect(status).toHaveText("Off");
  await expect(button(row, "Copy command")).toHaveCount(0);

  if (noKey) {
    step = "show the original missing-key startup failure";
    await adminAction("start");
    await expect(status).toHaveText("Fault", { timeout: 35000 });
    await expect(row.getByText("MODEL_KEY_REQUIRED", { exact: true })).toBeVisible();
    await expect(button(row, "Start worker")).toBeEnabled();
    const fault = (await overview()).worker;
    expect(fault).toMatchObject({ alive: false, error_code: "MODEL_KEY_REQUIRED" });
    await expect.poll(() => exited(fault.pid)).toBe(true);
    report.stages.push({ step, fault });
  } else {
    if (interrupt) await lockLedger();
    step = "queue a real Alpha camera capture while the worker is stopped";
    const queued = await captureWhileOff();
    report.stages.push({ step, ...queued });
    await save();

    step = "start original Mind Palace and run the queued capture up to the paid-call guard";
    const launched = await startWorker();
    if (interrupt) {
      await expect.poll(() => ledgerWaiter(launched.worker.pid), { timeout: 15000 }).toBe(true);
      const active = (await overview()).jobs[0];
      expect(active).toMatchObject({ id: queued.queued.id, status: "running", result: null });
      report.stages.push({ step, launched, active, kernelLedgerWaitVerified: true });
    } else {
      await expect.poll(async () => (await overview()).jobs[0]?.error_code).toBe("MODEL_GLOBAL_BUDGET_INVALID");
      const failed = (await overview()).jobs[0];
      expect(failed).toMatchObject({ id: queued.queued.id, status: "failed", result: null });
      expect(await missing(ledger)).toBe(true);
      report.stages.push({ step, launched, failed });
    }
    await admin.screenshot({ path: artifacts + "/memory-worker-ready.png" });
    await save();

    step = "stop and restart through Admin without retrying a terminal job";
    await adminAction("stop");
    await expect(status).toHaveText("Off");
    await expect(memory.getByText("Worker unavailable", { exact: true })).toBeVisible();
    await expect.poll(() => exited(launched.worker.pid)).toBe(true);
    const terminal = (await overview()).jobs[0];
    expect(terminal.id).toBe(queued.queued.id);
    expect(terminal.result).toBeNull();
    expect(terminal.steps.some(item => item.http_status || item.event === "request_failed")).toBe(false);
    if (interrupt) {
      expect(terminal).toMatchObject({ status: "interrupted", error_code: "WORKER_INTERRUPTED" });
      expect(JSON.parse(await readFile(ledger, "utf8"))).toEqual({ limit: 1, attempts: 1, reserved_at: [] });
      locker.stdin.end();
      await once(locker, "exit");
      locker = null;
    }
    const restarted = await startWorker();
    expect(restarted.worker.pid).not.toBe(launched.worker.pid);
    expect((await overview()).jobs).toEqual([terminal]);
    report.stages.push({ step, restarted, terminal });

    step = "shut down the owned supervisor and preserve the original memory capture";
    process.kill(owner, "SIGTERM");
    await expect.poll(() => exited(restarted.worker.pid)).toBe(true);
    await expect(memory.getByText("Worker unavailable", { exact: true })).toBeVisible();
    expect((await overview()).captures[0].image_sha).toBe(queued.capture.image_sha);
  }

  for (const [index, id] of ["alpha", "bravo", "charlie"].entries()) {
    const after = await camera(id);
    expect(after).not.toBe(frames[index]);
    expect(source(after)).toBe(source(frames[index]));
  }
  if (noKey) process.kill(owner, "SIGTERM");
  report.stages.push({ step, peerCamerasVerified: true });
} catch (error) {
  report.failure = { step, error: String(error) };
  await admin.screenshot({ path: artifacts + "/memory-admin-failure.png" }).catch(() => {});
  await operator.screenshot({ path: artifacts + "/memory-operator-failure.png" }).catch(() => {});
  throw error;
} finally {
  if (locker) locker.stdin.end();
  await save();
  await browser.close();
}
