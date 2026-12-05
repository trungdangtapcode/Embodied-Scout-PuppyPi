import { createHash } from "node:crypto";
import { mkdir, readFile, rename, writeFile } from "node:fs/promises";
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
const imageRequests = /\/api\/evidence\/[a-f0-9]{64}$/;
const shot = name => page.screenshot({ path: join(output, name + ".png") });
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const sessionUrl = id => base + "/api/tracking/sessions/" + id;
const report = { blocked_image_requests: 0 };
let step = "publish a live observation from the original SAM and Cutie worker";

async function readJson(url) {
  const response = await page.request.get(url, { timeout: 4000 });
  try {
    expect(response.ok()).toBe(true);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

const session = id => readJson(sessionUrl(id) + "?renew_lease=false");
const observation = ({ sequence, generation, frame_id, image_sha, mask_sha }) =>
  ({ sequence, generation, frame_id, image_sha, mask_sha });

try {
  const authentication = await page.request.post(base + "/api/session", {
    data: { token: (await readFile(env.PUPPYPI_HANDOFF_PAIRING_FILE, "utf8")).trim() },
  });
  expect(authentication.ok()).toBe(true);
  await authentication.dispose();
  await page.goto(base);
  await button("Observe").click();
  await button("Track target").click();
  const target = await previewTarget(page, base, targetBoxFromEnvironment(), session);

  await page.evaluate(() => {
    window.trackingEvidencePaints = [];
    addEventListener("puppypi-tracking-painted", event => window.trackingEvidencePaints.push(event.detail));
  });
  await page.route(imageRequests, async route => {
    const livePainted = await page.evaluate(() => window.trackingEvidencePaints.some(item =>
      item.observation_state === "tracked_unverified" && item.stream_phase_after === "live"));
    if (livePainted) {
      report.blocked_image_requests++;
      await route.abort("failed");
    } else {
      await route.continue();
    }
  });
  await button("Track this object").click();
  await page.waitForFunction(() => window.trackingEvidencePaints.some(item =>
    item.observation_state === "tracked_unverified" && item.stream_phase_after === "live"), undefined, { timeout: 12000 });

  step = "retain the last complete pair during an image transfer failure and stop normally";
  await expect(evidence.getByRole("alert")).toBeVisible({ timeout: 5000 });
  const lastPaint = await page.evaluate(() => window.trackingEvidencePaints.at(-1));
  report.retained = observation(lastPaint);
  expect(report.blocked_image_requests).toBeGreaterThan(0);
  await expect(evidence).toHaveAttribute("data-frame-id", lastPaint.frame_id);
  await expect(evidence).toHaveAttribute("data-image-sha", lastPaint.image_sha);
  await expect(evidence).toHaveAttribute("data-mask-sha", lastPaint.mask_sha);
  await shot("live-transfer-interrupted");
  const stopAck = page.waitForResponse(response => response.url() === sessionUrl(target.id) + "/stop");
  await button("Stop tracking").click();
  const stopped = await stopAck;
  expect(stopped.ok()).toBe(true);
  const terminal = await stopped.json();
  expect(terminal).toMatchObject({
    status: "stopped", generation: lastPaint.generation + 1, stream: { phase: "closed", pending: 0 },
  });
  await expect(task.locator(".tracking-status")).toContainText("stopped");
  await page.unroute(imageRequests);
  const final = terminal.latest;
  expect(final.sequence).toBeGreaterThan(lastPaint.sequence);
  expect(final.image_sha).toMatch(/^[a-f0-9]{64}$/);
  expect(final.mask_sha).toMatch(/^[a-f0-9]{64}$/);
  report.historical = observation(final);

  step = "reopen a genuinely missing archived image";
  await task.getByRole("button", { name: "Camera", exact: true }).click();
  const imagePath = join(store, "images", final.image_sha + ".png");
  const heldPath = join(output, final.image_sha + ".held.png");
  const imageUrl = base + "/api/evidence/" + final.image_sha;
  expect(hash(await readFile(imagePath))).toBe(final.image_sha);
  await rename(imagePath, heldPath);
  try {
    const missingImage = page.waitForResponse(response => response.url() === imageUrl);
    await button("Track target").click();
    const response = await missingImage;
    expect(response.ok()).toBe(false);
    const inspection = await page.request.get(imageUrl);
    try {
      expect(inspection.status()).toBe(response.status());
      const rejection = await inspection.json();
      expect(rejection.error.code).toBe("EVIDENCE_MISSING");
      report.archive_rejection = { status: response.status(), code: rejection.error.code };
    } finally {
      await inspection.dispose();
    }
    await expect(evidence.getByRole("alert")).toBeVisible();
    await expect(evidence).not.toHaveAttribute("data-frame-id", /.+/);
    await shot("historical-image-missing");
  } finally {
    await rename(heldPath, imagePath);
  }

  step = "restore the exact file and retry it in place";
  const restored = await page.request.get(imageUrl);
  try {
    expect(restored.ok()).toBe(true);
    expect(hash(await restored.body())).toBe(final.image_sha);
  } finally {
    await restored.dispose();
  }
  const retry = evidence.getByRole("button", { name: "Retry image", exact: true });
  await expect(retry).toBeVisible({ timeout: 2000 });
  await retry.click();
  await page.waitForFunction(({ generation, sequence }) => window.trackingEvidencePaints.some(item =>
    item.generation === generation && item.sequence === sequence), observation(final));
  await expect(evidence.getByText("Historical evidence", { exact: true })).toBeVisible();
  await expect(evidence.getByRole("alert")).toHaveCount(0);
  await expect(evidence).toHaveAttribute("data-frame-id", final.frame_id);
  await expect(evidence).toHaveAttribute("data-image-sha", final.image_sha);
  await expect(evidence).toHaveAttribute("data-mask-sha", final.mask_sha);
  const after = await session(target.id);
  expect(after).toMatchObject({
    id: target.id, status: "stopped", generation: terminal.generation, stream: { phase: "closed", pending: 0 },
  });
  expect(observation(after.latest)).toEqual(report.historical);
  expect((await readJson(base + "/api/state")).control.armed).toBe(false);
  await shot("historical-pair-restored");
  report.status = "PASS";
} catch (error) {
  report.status = "FAIL";
  report.failure = { step, message: String(error) };
  await shot("evidence-retry-failure").catch(() => {});
  throw error;
} finally {
  await writeFile(join(output, "evidence-retry.json"), JSON.stringify(report, null, 2) + "\n");
  await browser.close();
}
