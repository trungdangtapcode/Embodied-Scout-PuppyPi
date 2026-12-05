import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { chromium, expect } from "../../../web/node_modules/@playwright/test/index.mjs";

const [operatorUrl, adminUrl, output] = process.argv.slice(2);
const previous = JSON.parse(await readFile(`${output}/admin-vision.json`, "utf8"));
const saved = previous.journeys.restart.completed;
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const operator = await browser.newPage({ viewport: previous.viewport });
const admin = await browser.newPage({ viewport: previous.viewport });
const panel = operator.getByRole("region", { name: "Learned visual perception", exact: true });
const report = { previousWorker: previous.lastWorker, interruptedJob: previous.lastJob, savedJob: saved.id };
let step = "pair the relaunched host and open Compare objects";

async function pair(page, url, label, filename, action) {
  await page.goto(url);
  const credential = (await readFile(`${output}/credentials/${filename}`, "utf8")).trim();
  await page.getByLabel(label).fill(credential);
  await page.getByRole("button", { name: action, exact: true }).click();
}

async function api(path) {
  const response = await operator.request.get(`${operatorUrl}/api/${path}`);
  try {
    expect(response.status()).toBe(200);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

try {
  await pair(operator, operatorUrl, "Pairing code", "pairing-code.txt", "Open Field Console");
  await operator.getByRole("button", { name: "Observe", exact: true }).click();
  await operator.getByRole("button", { name: "Compare objects", exact: true }).click();
  await expect(operator.getByAltText("Robot camera view")).toBeVisible();
  await expect(panel.getByRole("alert")).toContainText("WORKER_INTERRUPTED");
  await panel.getByRole("checkbox").first().check();
  await expect(panel.getByRole("button", { name: "Analyze camera window" })).toBeDisabled();

  step = "confirm the interrupted job and idle worker";
  const ended = await api(`vision/jobs/${previous.lastJob}`);
  expect(ended).toMatchObject({ status: "interrupted", error_code: "WORKER_INTERRUPTED", result: null });
  await pair(admin, adminUrl, "Admin access code", "admin-access-code.txt", "Open administration");
  const module = admin.locator(".module-row").filter({ hasText: "Object comparison" });
  await module.locator("summary").click();
  await expect(module.locator(".module-runtime")).toHaveText("Off");
  await admin.screenshot({ path: `${output}/restart-worker-off.png` });

  step = "reopen the completed job and check the saved image bytes";
  await panel.getByRole("button", { name: /^Executed \/ quality unverified/ }).click();
  const image = panel.getByRole("img", { name: "Model detections on saved camera image" }).locator("image");
  const expected = saved.result.frames[0].image_sha;
  await expect(image).toHaveAttribute("href", `/api/evidence/${expected}`);
  const media = await operator.request.get(`${operatorUrl}/api/evidence/${expected}`);
  try {
    expect(media.status()).toBe(200);
    report.savedImageSha256 = createHash("sha256").update(await media.body()).digest("hex");
    expect(report.savedImageSha256).toBe(expected);
  } finally {
    await media.dispose();
  }
  expect((await api(`vision/jobs/${saved.id}`)).result).toEqual(saved.result);
  const overview = await api("vision");
  expect(overview.worker).toBeNull();
  expect(overview.jobs.filter(job => ["queued", "running"].includes(job.status))).toHaveLength(0);
  report.statuses = Object.fromEntries(overview.jobs.map(job => [job.id, job.status]));
  report.outcome = "passed";
  await operator.screenshot({ path: `${output}/restart-saved-result.png` });
} catch (error) {
  report.failure = { step, message: String(error) };
  await operator.screenshot({ path: `${output}/restart-failure.png` }).catch(() => {});
  throw error;
} finally {
  try {
    await writeFile(`${output}/host-restart.json`, JSON.stringify(report, null, 2) + "\n");
  } finally {
    await browser.close();
  }
}
