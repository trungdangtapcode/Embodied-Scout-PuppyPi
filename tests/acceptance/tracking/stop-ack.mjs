import { execFileSync } from "node:child_process";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { chromium, expect } from "../../../web/node_modules/@playwright/test/index.mjs";
import { previewTarget, targetBoxFromEnvironment } from "./target-preview.mjs";

const env = process.env;
const base = env.PUPPYPI_HANDOFF_URL;
const output = env.PUPPYPI_HANDOFF_RUN;
const store = resolve(env.TEACH_FIND_DATA_DIR);
if (store !== join(dirname(output), "store")) throw new Error("The charter requires its isolated tracking store.");

await mkdir(output, { recursive: true });
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 900, height: 420 }, hasTouch: true });
const button = name => page.getByRole("button", { name, exact: true });
const task = page.getByRole("region", { name: "Interactive target tracking" });
const evidence = page.getByRole("region", { name: "Paired tracking evidence" });
const stop = button("Stop tracking");
const shot = name => page.screenshot({ path: join(output, name + ".png") });
const sessionPath = id => "/tracking/sessions/" + id;
const stopUrl = id => base + "/api" + sessionPath(id) + "/stop";
const report = {};
let step = "pair and publish an original Cutie observation";
const release = Promise.withResolvers();
const target = targetBoxFromEnvironment();

async function read(path) {
  const response = await page.request.get(base + "/api" + path, { timeout: 4000 });
  try {
    expect(response.ok()).toBe(true);
    return await response.json();
  } finally {
    await response.dispose();
  }
}
const session = id => read(sessionPath(id) + "?renew_lease=false");
const preview = () => previewTarget(page, base, target, session);
const storedLease = id => JSON.parse(execFileSync("python3", ["-c", `
import json, sqlite3, sys
from pathlib import Path

path, sid = sys.argv[1:]
with sqlite3.connect(Path(path).as_uri() + "?mode=ro", uri=True) as database:
    database.row_factory = sqlite3.Row
    row = database.execute(
        "SELECT lease_until, expires_at, status, generation FROM tracking_sessions WHERE id=?", (sid,)
    ).fetchone()
print(json.dumps(dict(row)))
`, join(store, "assistant.sqlite3"), id], { encoding: "utf8", timeout: 5000 }));

async function dropOneStop(id) {
  const url = stopUrl(id);
  const dropped = Promise.withResolvers();
  await page.route(url, async route => {
    await route.abort("failed");
    dropped.resolve();
  }, { times: 1 });
  await stop.click();
  await dropped.promise;
  await expect(task.getByRole("alert")).toContainText("Tracking stop was not confirmed.");
  await expect(stop).toBeEnabled();
}

try {
  const paired = await page.request.post(base + "/api/session", {
    data: { token: (await readFile(env.PUPPYPI_HANDOFF_PAIRING_FILE, "utf8")).trim() },
  });
  expect(paired.ok()).toBe(true);
  await page.goto(base);
  await button("Observe").click();
  await button("Track target").click();
  await expect(stop).toHaveCount(0);
  const first = await preview();
  const responseHeld = Promise.withResolvers();
  const lateResponse = Promise.withResolvers();
  await page.route(stopUrl(first.id), async route => {
    try {
      const actual = await route.fetch({ timeout: 4000 });
      responseHeld.resolve({ status: actual.status(), body: await actual.json() });
      await release.promise;
      await route.fulfill({ response: actual }).catch(() => {});
      await actual.dispose();
    } catch (error) {
      responseHeld.reject(error);
    } finally {
      lateResponse.resolve();
    }
  }, { times: 1 });

  await page.evaluate(() => {
    window.stopCharterPaints = [];
    addEventListener("puppypi-tracking-painted", event => window.stopCharterPaints.push(event.detail));
  });
  await button("Track this object").click();
  await page.waitForFunction(() => window.stopCharterPaints.some(item =>
    item.observation_state === "tracked_unverified" && item.stream_phase_after === "live"), undefined, { timeout: 8000 });
  const before = await session(first.id);
  expect(before.status).toBe("running");
  await stop.evaluate(element => {
    element.addEventListener("click", () => {
      window.stopSnapshot = {
        frame: document.querySelector(".tracking-evidence").dataset.frameId,
        count: window.stopCharterPaints.length,
      };
    }, { capture: true, once: true });
  });
  step = "recover a genuine server Stop with the response withheld";
  const started = performance.now();
  await stop.click();
  const { frame: painted, count: paintsBefore } = await page.evaluate(() => window.stopSnapshot);
  const held = await responseHeld.promise;
  expect(held.status).toBe(200);
  expect(held.body).toMatchObject({ status: "stopped", generation: before.generation + 1, stream: { phase: "closed", pending: 0 } });
  report.held = { id: first.id, frame: painted, status: held.body.status, generation: held.body.generation,
    accepted_ms: Math.round(performance.now() - started) };
  await shot("stop-response-held");
  await expect(task.locator(".tracking-status")).toContainText("stopped", { timeout: 1500 });
  await expect(evidence).toHaveAttribute("data-frame-id", painted);
  expect(await page.evaluate(() => window.stopCharterPaints.length)).toBe(paintsBefore);
  report.held.reconciled_ms = Math.round(performance.now() - started);
  release.resolve();
  await lateResponse.promise;
  await expect(task.locator(".tracking-status")).toContainText("stopped");
  expect((await session(first.id)).generation).toBe(held.body.generation);
  await shot("stop-confirmed-without-reply");

  step = "drop Stop before delivery and observe the original preview expire";
  await button("New target").click();
  const second = await preview();
  await dropOneStop(second.id);
  const readWithoutRenewal = page.waitForResponse(response =>
    response.url().includes(sessionPath(second.id)) && response.url().includes("renew_lease=false"));
  await readWithoutRenewal;
  const admitted = storedLease(second.id);
  expect(admitted.status).toBe("preview_ready");
  expect(admitted.expires_at).toBeLessThan(admitted.lease_until);
  await shot("stop-acknowledgement-missing");
  await task.getByRole("button", { name: "Camera", exact: true }).click();
  await button("Track target").click();
  await expect(task.getByRole("alert")).toContainText("Tracking stop was not confirmed.");
  expect(storedLease(second.id)).toEqual(admitted);
  await expect.poll(() => storedLease(second.id), { timeout: 20000, intervals: [250, 500] })
    .toEqual({ ...admitted, status: "failed", generation: admitted.generation + 1 });
  await expect(task.locator(".tracking-status")).toContainText("failed");
  expect((await session(second.id)).error_code).toBe("TRACKING_EXPIRED");
  report.expiry = { id: second.id, before: admitted, after: storedLease(second.id) };

  step = "retry a dropped Stop explicitly on a fresh preview";
  await button("New target").click();
  const third = await preview();
  const current = await session(third.id);
  await dropOneStop(third.id);
  const acknowledgement = page.waitForResponse(response => response.url() === stopUrl(third.id));
  await stop.click();
  const response = await acknowledgement;
  expect(response.ok()).toBe(true);
  const final = await response.json();
  expect(final).toMatchObject({ status: "stopped", generation: current.generation + 1 });
  await expect(task.locator(".tracking-status")).toContainText("stopped");
  expect((await read("/state")).control.armed).toBe(false);
  report.retry = { id: third.id, status: final.status, generation: final.generation };
  report.status = "PASS";
} catch (error) {
  report.status = "FAIL";
  report.failure = { step, message: String(error) };
  await shot("stop-ack-failure").catch(() => {});
  throw error;
} finally {
  release.resolve();
  await writeFile(join(output, "stop-ack.json"), JSON.stringify(report, null, 2) + "\n");
  await browser.close();
}
