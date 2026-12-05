import { createHash } from "node:crypto";
import { join } from "node:path";
import { hitTarget } from "../../common/hit-target.mjs";
import { renderedJpegDigest } from "../../common/rendered-jpeg.mjs";
import { artifacts, button, chromium, credential, expect, holdResponse, operatorUrl } from "../support/browser.mjs";
import { writeFleetReport } from "../support/report.mjs";

const viewport = { width: 667, height: 375 };
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport, hasTouch: true });
const robot = operatorUrl + "/api/robots/alpha";
const toolsButton = button(page, "Camera tools");
const tools = page.getByRole("dialog", { name: "Camera tools" });
const settings = page.getByRole("dialog", { name: "Console settings" });
const report = { viewport, observations: {}, findings: [] };
const shot = name => page.screenshot({ path: join(artifacts, name + ".png") });
const remember = async () => writeFleetReport(join(artifacts, "capture-feedback.json"), report);
const check = (condition, finding) => { if (!condition) report.findings.push(finding); };
const sha = bytes => createHash("sha256").update(bytes).digest("hex");

async function cameraGeometry() {
  const image = page.getByAltText("Robot camera view");
  await expect.poll(() => image.evaluate(node => node.naturalWidth)).toBeGreaterThan(0);
  return image.evaluate(node => {
    const { x, y, width, height } = node.getBoundingClientRect();
    const scale = Math.min(width / node.naturalWidth, height / node.naturalHeight);
    const fitted = [node.naturalWidth * scale, node.naturalHeight * scale];
    const fitLeft = x + (width - fitted[0]) / 2;
    const fitTop = y + (height - fitted[1]) / 2;
    const covered = [];
    for (let row = 0; row < 10; row++) {
      for (let column = 0; column < 10; column++) {
        const hit = document.elementFromPoint(fitLeft + (column + 0.5) * fitted[0] / 10,
          fitTop + (row + 0.5) * fitted[1] / 10);
        if (hit !== node) covered.push({ row, column, blocker: hit?.className ?? null });
      }
    }
    return { fitLeft, fitTop, fitted, covered };
  });
}

async function inspectImage(alt, path, navigate) {
  await navigate();
  const image = page.getByAltText(alt);
  await expect(image).toHaveAttribute("data-source-url", path);
  return renderedJpegDigest(image);
}

let step = "pair and open Drive";
let delayed;
try {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").tap();
  await page.getByRole("combobox", { name: "Select robot" }).selectOption("alpha");
  await page.waitForURL(operatorUrl + "/robots/alpha");
  await button(page, "Drive").tap();
  await expect(button(page, "Arm controls")).toBeEnabled();
  const before = await cameraGeometry();
  await shot("capture-before");

  step = "compare live camera geometry after an actual capture";
  await toolsButton.tap();
  const firstReply = page.waitForResponse(response => response.url() === robot + "/captures");
  await button(tools, "Capture").tap();
  const first = await firstReply;
  expect(first.status()).toBe(201);
  const firstCapture = await first.json();
  await expect(tools).toHaveCount(0);
  await expect(page.getByText(/^Saved capture/).first()).toBeVisible();
  const after = await cameraGeometry();
  const stop = await hitTarget(button(page, "STOP"));
  const arm = await hitTarget(button(page, "Arm controls"));
  const captureTools = await hitTarget(toolsButton);
  report.observations.capture = { firstCapture, before, after, stop, arm, captureTools };
  await shot("capture-saved");
  check(after.covered.length <= before.covered.length, "Capture feedback covered previously reachable camera pixels.");
  check(after.fitted.every((size, index) => size >= before.fitted[index] - 1), "Capture feedback shrank the live frame.");
  check(stop.reachable && arm.reachable && captureTools.reachable, "Capture feedback obstructed controls.");
  await remember();

  step = "deliver a saved capture after the operator switches dialogs";
  await toolsButton.tap();
  delayed = await holdResponse(page, robot + "/captures");
  await button(tools, "Capture").tap();
  const response = await delayed.received();
  expect(response.status).toBe(201);
  const latest = response.body;
  await button(tools, "Close").tap();
  await button(page, "Console settings").tap();
  await expect(settings).toBeVisible();
  await shot("capture-pending-settings");
  delayed.release();
  expect(await delayed.finished).toBe("released");
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  const settingsStayedOpen = await settings.isVisible();
  const settingsHasFocus = settingsStayedOpen && await settings.evaluate(node => node.contains(document.activeElement));
  report.observations.delayed = { latest, settingsStayedOpen, settingsHasFocus };
  await shot("capture-delivered-settings");
  check(settingsStayedOpen && settingsHasFocus, "An older capture completion dismissed Settings or stole focus.");
  await remember();
  if (settingsStayedOpen) await button(settings, "Close").tap();

  step = "reopen the exact saved JPEG in Memory and Replay";
  const path = `/api/robots/alpha/recordings/${latest.id}/frames/0`;
  const source = await page.request.get(operatorUrl + path);
  expect(source.status()).toBe(200);
  const sourceSha = sha(await source.body());
  await toolsButton.tap();
  await expect(tools.getByText(latest.frame_id, { exact: false })).toBeVisible();
  const memorySha = await inspectImage("Selected recorded capture", path, () =>
    button(tools, "Use capture in memory").tap());
  const replaySha = await inspectImage("Recorded source frame", path, () => button(page, "Replay").tap());
  const state = await (await page.request.get(robot + "/state")).json();
  report.observations.readback = { sourceSha, memorySha, replaySha, frame: latest.frame_id, armed: state.control.armed };
  expect(memorySha).toBe(sourceSha);
  expect(replaySha).toBe(sourceSha);
  expect(state.control.armed).toBe(false);
  await shot("capture-replay");
  await remember();

  step = "capture commits but the browser does not receive the response before its deadline";
  await button(page, "Drive").tap();
  await toolsButton.tap();
  delayed = await holdResponse(page, robot + "/captures");
  let captureRequests = 0;
  page.on("request", request => {
    if (request.url() === robot + "/captures" && request.method() === "POST") captureRequests++;
  });
  const started = performance.now();
  await button(tools, "Capture").tap();
  const committed = await delayed.received();
  expect(committed.status).toBe(201);
  await button(tools, "Close").tap();
  await toolsButton.tap();
  await expect(button(tools, "Saving capture…")).toBeDisabled();
  await expect(button(tools, "Capture")).toBeEnabled({ timeout: 8000 });
  const timeoutObservedMs = performance.now() - started;
  await button(tools, "Close").tap();
  await expect(page.getByText("Capture confirmation timed out. Check Replay for the saved image.", { exact: true })).toBeVisible();
  await shot("capture-confirmation-timeout");
  delayed.release();
  const delivery = await delayed.finished;
  const recoveredPath = `/api/robots/alpha/recordings/${committed.body.id}/frames/0`;
  const recoveredSha = await inspectImage("Recorded source frame", recoveredPath, () => button(page, "Replay").tap());
  expect(captureRequests).toBe(1);
  report.observations.timeout = { committed: committed.body, timeoutObservedMs, delivery, recoveredSha, captureRequests };
  expect(report.findings).toEqual([]);
  report.status = "PASS";
} catch (error) {
  report.status = "FAIL";
  report.failure = { step, message: String(error) };
  await shot("capture-feedback-failure").catch(() => {});
  throw error;
} finally {
  delayed?.release();
  await remember();
  await browser.close();
}
