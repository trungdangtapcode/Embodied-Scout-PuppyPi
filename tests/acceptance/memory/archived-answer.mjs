import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { chromium, expect } from "../../../web/node_modules/@playwright/test/index.mjs";

const [origin, expectedPath, output] = process.argv.slice(2);
const expected = JSON.parse(await readFile(expectedPath, "utf8"));
const sha256 = bytes => createHash("sha256").update(bytes).digest("hex");
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const memory = page.getByRole("region", { name: "Mind Palace memory", exact: true });
const result = memory.getByRole("region", { name: "Mind Palace result", exact: true });
const button = (scope, name) => scope.getByRole("button", { name, exact: true });
const report = { job: expected.job_id, browser: browser.version(), checks: [] };
let step = "pair on the hosted operator origin";

async function openArchivedAnswer() {
  await button(page, "Memory").click();
  await button(page, "Room memory").click();
  await expect(memory.getByText("Worker unavailable", { exact: true })).toBeVisible();
  await button(memory, "Execution history").click();
  await memory.getByRole("button", { name: expected.question }).click();
  await expect(result.getByRole("heading", { name: expected.question, exact: true })).toBeVisible();
  await expect(result.locator(".memory-answer-text")).toHaveText(expected.answer);
}

async function checkCitations() {
  const fetched = [];
  for (const citation of expected.citations) {
    const image = result.locator(`img[src$="/${citation.image_sha}"]`);
    await image.scrollIntoViewIfNeeded();
    await image.evaluate(element => element.decode());
    const src = await image.evaluate(element => element.currentSrc);
    const response = await page.request.get(src);
    try {
      expect(response.ok()).toBe(true);
      const digest = sha256(await response.body());
      expect(digest).toBe(citation.image_sha);
      fetched.push({ id: citation.id, sha256: digest });
    } finally {
      await response.dispose();
    }
  }
  return fetched;
}

try {
  await page.goto(origin);
  await page.getByLabel("Pairing code").fill("synthetic-stream-acceptance");
  await button(page, "Open Field Console").click();

  step = "open the stored question and decode original cited bytes";
  await openArchivedAnswer();
  report.checks.push({ width: 1440, citations: await checkCitations() });
  await page.screenshot({ path: `${output}/readback-desktop.png` });

  step = "reopen the same result after reload in landscape";
  await page.setViewportSize({ width: 900, height: 420 });
  await page.reload();
  await openArchivedAnswer();
  report.checks.push({ width: 900, citations: await checkCitations() });
  await page.screenshot({ path: `${output}/readback-landscape.png` });
  report.answer_sha256 = sha256(await result.locator(".memory-answer-text").textContent());
  report.outcome = "passed";
} catch (error) {
  report.outcome = "failed";
  report.first_divergence = step;
  report.error = String(error);
  await page.screenshot({ path: `${output}/failure.png` }).catch(() => {});
  throw error;
} finally {
  await writeFile(`${output}/readback.json`, JSON.stringify(report, null, 2) + "\n");
  await browser.close();
}
