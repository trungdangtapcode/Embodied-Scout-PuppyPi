import { spawn } from "node:child_process";
import { writeFile } from "node:fs/promises";
import { chromium, expect } from "../../../../web/node_modules/@playwright/test/index.mjs";
import { artifacts, button, credential, env, operator } from "../browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1200, height: 720 } });
const telemetry = page.getByRole("dialog", { name: "Telemetry Console" });
const banner = telemetry.getByRole("alert");
const run = {};
const save = () => writeFile(artifacts + "/collector-recovery-results.json", JSON.stringify(run, null, 2) + "\n");
async function read(path) {
  const response = await page.request.get(operator + path);
  try {
    expect(response.status()).toBe(200);
    return await response.json();
  } finally {
    await response.dispose();
  }
}
const overview = () => read("/api/telemetry");
const live = () => read("/api/telemetry/live?limit=5");
const compact = (status, current) => ({
  active: status.active_id, archive: status.archive_error, warning: status.live_error,
  dropped: status.dropped, frame: current.current.camera.frame_id,
  stream: current.stream_id, resources: status.resources,
});
let lock;
let step = "pair and open normal Telemetry Live";
try {
  page.setDefaultTimeout(8500);
  await page.goto(operator);
  await page.getByLabel("Pairing code").fill(credential("pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await button(page, "Telemetry").click();
  await expect(telemetry).toBeVisible();
  let initial;
  await expect.poll(async () => {
    initial = await overview();
    return initial.resources?.source;
  }).toBe("original_psutil_owned_processes");
  const initialLive = await live();
  run.before = compact(initial, initialLive);

  step = "hold a real read-blocking reservation on the worker database";
  lock = spawn("python3", ["-c", `
import select
import sqlite3
import sys

with sqlite3.connect("file:" + sys.argv[1] + "?mode=rw", uri=True, timeout=2) as db:
    mode = db.execute("PRAGMA journal_mode").fetchone()[0]
    if mode != "delete":
        raise RuntimeError("This charter requires the default rollback journal, got " + mode)
    db.execute("BEGIN EXCLUSIVE")
    print("READY", flush=True)
    select.select([sys.stdin], [], [], 12)
    db.rollback()
`, env.SCOUT_DATA_DIR + "/assistant.sqlite3"], { stdio: ["pipe", "pipe", "inherit"] });
  await new Promise((resolve, reject) => {
    lock.stdout.once("data", data => String(data).includes("READY") ? resolve() : reject(new Error(String(data))));
    lock.once("error", reject);
    lock.once("exit", code => reject(new Error("Worker database reservation exited: " + code)));
  });
  await expect(banner).toContainText("Worker inventory collection failed: OperationalError: database is locked");
  await expect.poll(async () => (await live()).current.camera.frame_id).not.toBe(run.before.frame);
  await expect.poll(async () => (await overview()).resources?.sampled_ns ?? 0).toBeGreaterThan(run.before.resources.sampled_ns);
  run.whileLocked = compact(await overview(), await live());
  expect(run.whileLocked.active).toBe(run.before.active);
  expect(run.whileLocked.archive).toBeNull();
  expect(run.whileLocked.stream).toBe(run.before.stream);
  expect(run.whileLocked.resources.source).toBe("original_psutil_owned_processes");
  expect(run.whileLocked.resources.processes.length).toBeGreaterThan(0);
  await page.screenshot({ path: artifacts + "/collector-warning.png" });
  await save();
  await new Promise(resolve => { lock.once("exit", resolve); lock.stdin.end("release\n"); });
  lock = undefined;

  step = "observe fresh worker and process samples after release";
  let recovered;
  await expect.poll(async () => {
    recovered = await overview();
    return recovered.live_error;
  }, { timeout: 7000 }).toBeNull();
  const later = await live();
  const saved = await read("/api/telemetry/sessions/" + initial.active_id + "/records?kind=collector_error");
  const resourceRecords = await read("/api/telemetry/sessions/" + initial.active_id + "/records?kind=resources");
  run.after = {
    ...compact(recovered, later),
    recordedError: saved.records.some(row => row.payload?.error?.includes("database is locked")),
    retainedProcessSampleDuringLock: resourceRecords.records.some(row =>
      row.payload?.worker_inventory_error?.includes("database is locked") &&
      row.payload.source === "original_psutil_owned_processes" && row.payload.processes.length > 0),
  };
  await page.screenshot({ path: artifacts + "/collector-after-release.png" });
  await save();
  expect(run.after.resources.sampled_ns).toBeGreaterThan(run.whileLocked.resources.sampled_ns);
  expect(run.after.dropped).toBeGreaterThan(run.before.dropped);
  expect(run.after.recordedError).toBe(true);
  expect(run.after.retainedProcessSampleDuringLock).toBe(true);
  expect(run.after.frame).not.toBe(run.whileLocked.frame);
  expect(run.after.active).toBe(run.before.active);
  expect(run.after.warning).toBeNull();
  await expect(banner).toHaveCount(0);
} catch (error) {
  run.failure = { step, message: String(error) };
  await save();
  throw error;
} finally {
  if (lock && lock.exitCode === null) lock.stdin.end("release\n");
  await browser.close();
}
