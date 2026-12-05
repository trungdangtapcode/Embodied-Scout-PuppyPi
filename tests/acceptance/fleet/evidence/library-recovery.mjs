import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { artifacts, button, chromium, credential, expect, openWorkspaceTool, operatorUrl } from "../support/browser.mjs";
import { writeFleetReport } from "../support/report.mjs";

const input = JSON.parse(await readFile(join(artifacts, "library-recovery-input.json"), "utf8"));
const report = { input, stages: [], pageErrors: [] };
const save = () => writeFleetReport(join(artifacts, "library.json"), report);
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1120, height: 750 } });
page.setDefaultTimeout(12000);
page.on("pageerror", error => report.pageErrors.push(error.message));
await page.addInitScript(() => {
  addEventListener("puppypi-camera-painted", event => { window.latestPaintedFrame = event.detail.frame_id; });
});
const card = () => page.getByRole("button").filter({ has: page.getByRole("heading", { name: input.name, exact: true }) });
const sourceSession = frame => frame.split(":")[0];
let step = "pair to the fresh Operator service";

async function select(robot) {
  await page.getByRole("combobox", { name: "Select robot" }).selectOption(robot);
  await page.waitForURL(`${operatorUrl}/robots/${robot}`);
  await button(page, "Observe").click();
  await expect.poll(() => page.evaluate(() => window.latestPaintedFrame), { timeout: 12000 }).toBeTruthy();
  const painted = await page.evaluate(() => window.latestPaintedFrame);
  const response = await page.request.get(`${operatorUrl}/api/robots/${robot}/state`);
  try {
    expect(response.status()).toBe(200);
    const { camera, control } = await response.json();
    expect(camera.fresh).toBe(true);
    expect(sourceSession(painted)).toBe(sourceSession(camera.frame_id));
    expect(control.armed).toBe(false);
    return painted;
  } finally {
    await response.dispose();
  }
}

async function library() {
  await button(page, "Memory").click();
  await openWorkspaceTool(page, "Library");
}

async function openReference() {
  await card().click();
  const detail = page.getByRole("dialog", { name: input.name, exact: true });
  const image = detail.getByAltText("Reference image", { exact: true });
  await expect.poll(() => image.evaluate(node => node.complete && node.naturalWidth > 0)).toBe(true);
  await detail.getByText("Reference methods and provenance", { exact: true }).click();
  const lineage = detail.locator(".registration-lineage");
  await expect(lineage).toContainText(input.frame);
  expect(JSON.parse(await lineage.textContent()).source.frame_id).toBe(input.frame);
  return detail;
}

async function assets(robot, status) {
  const result = {};
  for (const hash of input.hashes) {
    const response = await page.request.get(`${operatorUrl}/api/robots/${robot}/enrollments/blobs/${hash}`);
    try {
      expect(response.status()).toBe(status);
      if (status === 200) {
        const digest = createHash("sha256").update(await response.body()).digest("hex");
        expect(digest).toBe(hash);
        result[hash] = digest;
      } else {
        result[hash] = response.status();
      }
    } finally {
      await response.dispose();
    }
  }
  return result;
}

try {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();

  step = "reopen Bravo's saved registration with an independent new live image";
  const bravo = await select("bravo");
  expect(sourceSession(bravo)).not.toBe(sourceSession(input.frame));
  await library();
  const detail = await openReference();
  report.stages.push({ step, painted: bravo, assets: await assets("bravo", 200) });
  await page.screenshot({ path: join(artifacts, "library-recovery-bravo.png") });
  await save();
  await button(detail, "Close").click();

  step = "check Alpha's separate live source, empty Library and unavailable assets";
  const alpha = await select("alpha");
  expect(sourceSession(alpha)).not.toBe(sourceSession(bravo));
  await library();
  await expect(page.getByText("Start with an object", { exact: true })).toBeVisible();
  await expect(card()).toHaveCount(0);
  report.stages.push({ step, painted: alpha, assets: await assets("alpha", 404) });
  await page.screenshot({ path: join(artifacts, "library-recovery-alpha.png") });
  await save();

  step = "return to Bravo and reopen the same registration in the same browser";
  const returned = await select("bravo");
  expect(sourceSession(returned)).toBe(sourceSession(bravo));
  await library();
  await openReference();
  report.stages.push({ step, painted: returned, assets: await assets("bravo", 200) });
  expect(report.pageErrors).toEqual([]);
} catch (error) {
  report.failure = { step, message: String(error) };
  await page.screenshot({ path: join(artifacts, "library-recovery-failure.png") }).catch(() => {});
  throw error;
} finally {
  await save();
  await browser.close();
}
