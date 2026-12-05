import { chromium } from "../../../web/node_modules/@playwright/test/index.mjs";
import assert from "node:assert/strict";
import { readFile, rename, writeFile } from "node:fs/promises";

const base = process.env.PUPPYPI_VISION_ACCEPTANCE_DIR;
if (!base) throw Error("Run through the disposable vision acceptance launcher");
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1100 } });
await page.addInitScript(() => {
  window.visionPaints = [];
  window.addEventListener("puppypi-camera-painted", event => {
    window.visionPaints.push(event.detail.frame_id);
    if (window.visionPaints.length > 80) window.visionPaints.shift();
  });
});
const results = [];
let step = "pair and upload references";
try {
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.goto("http://127.0.0.1:18768");
  await page.getByLabel("Pairing code").fill("synthetic-vision-acceptance");
  await page.getByRole("button", { name: "Open Field Console" }).click();
  const manifest = JSON.parse(await readFile(base + "/truth.json", "utf8"));
  // Enroll through the real Library UI. These names/images are explicit inputs.
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  for (const key of manifest.reference_keys) {
    await page.getByRole("button", { name: "Upload references", exact: true }).click();
    await page.getByLabel("Object name", { exact: true }).fill(key);
    await page.locator("input[type=file]").setInputFiles([0, 1, 2].map(i => `${base}/reference-${key}-${i}.png`));
    await page.getByRole("button", { name: "Save to library" }).click();
    await page.getByRole("heading", { name: key, exact: true }).waitFor();
  }
  step = "open Observe and Compare objects";
  await page.getByRole("button", { name: "Observe", exact: true }).click();
  await page.getByRole("button", { name: "Compare objects", exact: true }).click();
  const panel = page.getByRole("region", { name: "Learned visual perception", exact: true });
  await panel.getByRole("checkbox").first().waitFor();
  for (const checkbox of await panel.getByRole("checkbox").all()) await checkbox.check();
  const get = async path => {
    const response = await page.request.get("http://127.0.0.1:18768/api" + path);
    if (!response.ok()) throw Error(await response.text());
    return response.json();
  };
  for (const scene of Object.keys(manifest.scenes)) {
    step = "analyze camera window for " + scene;
    const oldFrame = await page.evaluate(() => window.visionPaints.at(-1));
    await writeFile(base + "/scene.next", scene);
    await rename(base + "/scene.next", base + "/scene.txt");
    await page.waitForFunction(({ oldSession, frameCount, changed }) => {
      const [session, sequence] = (window.visionPaints.at(-1) || "").split(":");
      return Number(sequence) >= frameCount && (!changed || session !== oldSession);
    }, { oldSession: oldFrame?.split(":")[0], frameCount: manifest.scenes[scene].length, changed: scene !== "moving" });
    const startPaint = await page.evaluate(() => window.visionPaints.at(-1));
    const [admission] = await Promise.all([
      page.waitForResponse(r => r.url().endsWith("/api/vision/jobs") && r.request().method() === "POST"),
      panel.getByRole("button", { name: "Analyze camera window" }).click(),
    ]);
    if (!admission.ok()) throw Error(await admission.text());
    const admitted = await admission.json();
    const frameId = admission.request().postDataJSON().frame_id;
    assert.ok(await page.evaluate(id => window.visionPaints.includes(id), frameId));
    let job;
    for (let i = 0; i < 240; i++) {
      job = await get("/vision/jobs/" + admitted.id);
      if (job && !["queued", "running"].includes(job.status)) break;
      await page.waitForTimeout(250);
    }
    if (job?.status !== "succeeded") throw Error(`Actual model execution failed: ${JSON.stringify(job)}`);
    assert.equal(job.result.frames.at(-1).frame_id, frameId);
    await page.waitForFunction(previous => window.visionPaints.at(-1) &&
      window.visionPaints.at(-1) !== previous, startPaint);
    results.push({ scene, job, camera: {
      submitted: frameId, before: startPaint, after: await page.evaluate(() => window.visionPaints.at(-1)),
    } });
    await writeFile(base + "/app-runs.json", JSON.stringify(results, null, 2));
    console.log(scene, job.status, job.result.frames.length, "frames");
    if (scene === "moving") {
      await panel.getByText("Run status: Executed / quality unverified", { exact: true }).waitFor();
      const dismiss = page.getByLabel("Dismiss notification");
      if (await dismiss.count()) await dismiss.click();
      const evidence = panel.getByRole("img", { name: "Model detections on saved camera image" });
      await evidence.waitFor();
      await evidence.scrollIntoViewIfNeeded();
      await page.screenshot({ path: base + "/desktop-vision.png" });
      await page.setViewportSize({ width: 900, height: 420 });
      await evidence.scrollIntoViewIfNeeded();
      await page.screenshot({ path: base + "/phone-vision.png" });
      if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)) throw Error("Phone overflow");
      await page.setViewportSize({ width: 1440, height: 1100 });
    }
  }
  if (errors.length) throw Error(errors.join("\n"));
} catch (error) {
  await writeFile(base + "/capture-failure.json", JSON.stringify({ step, error: String(error) }, null, 2));
  await page.screenshot({ path: base + "/capture-failure.png" }).catch(() => {});
  throw error;
} finally {
  await browser.close();
}
