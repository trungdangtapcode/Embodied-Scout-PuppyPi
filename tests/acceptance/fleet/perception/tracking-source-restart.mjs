import { chromium, expect, adminUrl, artifacts, button, credential, operatorUrl, sourceImagePoints } from "../support/browser.mjs";
import { writeFleetReport } from "../support/report.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const operator = await browser.newPage({ viewport: { width: 900, height: 420 } });
const admin = await browser.newPage({ viewport: { width: 1190, height: 680 } });
const bravo = admin.getByRole("article", { name: "PuppyPi Bravo", exact: true });
const worker = admin.locator(".module-row").filter({ hasText: "Interactive tracking" });
const approve = button(operator, "Track this object");
const robotUrl = operatorUrl + "/api/robots/bravo";
const adminRobotUrl = adminUrl + "/api/fleet/robots/bravo";
const report = { peer: {}, pageErrors: [] };
let step = "pair Scout and Admin to an isolated Fleet";
for (const page of [operator, admin]) page.on("pageerror", error => report.pageErrors.push(error.message));

const shot = (page, name) => page.screenshot({ path: `${artifacts}/tracking-source-${name}.png` });
async function read(pending) {
  const response = await pending;
  try {
    expect(response.ok(), await response.text()).toBe(true);
    return await response.json();
  } finally {
    await response.dispose?.();
  }
}
const sessionUrl = id => `${robotUrl}/tracking/sessions/${id}`;
const session = id => read(operator.request.get(sessionUrl(id)));
const state = id => read(operator.request.get(`${operatorUrl}/api/robots/${id}/state`));
const overview = () => read(operator.request.get(robotUrl + "/tracking"));
const scope = frame => frame.split(":")[0];

async function simulator(action, label) {
  const reply = admin.waitForResponse(r => r.request().method() === "POST" && r.url() === adminRobotUrl + "/" + action);
  await button(bravo, label).click();
  return read(reply);
}

async function finishOperation(id) {
  let operation;
  await expect.poll(async () => {
    const inventory = await read(admin.request.get(adminUrl + "/api/fleet/robots"));
    operation = inventory.robots.find(robot => robot.id === "bravo").operation;
    return operation?.id === id ? operation.state : "";
  }, { timeout: 60000 }).toMatch(/^(succeeded|failed)$/);
  expect(operation.state, JSON.stringify(operation)).toBe("succeeded");
  return operation;
}

async function preview() {
  const pinned = operator.waitForResponse(r => r.request().method() === "POST" &&
    r.url() === robotUrl + "/tracking/anchors");
  await button(operator, "Select target").click();
  const target = await read(pinned);
  const frozen = operator.getByRole("img", { name: "Frozen target selection image", exact: true });
  await expect(frozen).toBeVisible();
  const [[x, y]] = await sourceImagePoints(frozen, [[0.70, 0.42]]);
  await operator.mouse.click(x, y);
  await button(operator, "Preview model mask").click();
  await expect(approve).toBeEnabled({ timeout: 15000 });
  const ready = await session(target.id);
  expect(ready.status).toBe("preview_ready");
  expect(ready.anchor.frame_id).toBe(target.anchor.frame_id);
  expect(ready.preview.anchor_image_sha).toBe(target.anchor.image_sha);
  expect(ready.preview.provenance.method).toBe("original_sam21_tiny_and_original_cutie_base_mega");
  return ready;
}

try {
  await operator.goto(operatorUrl);
  await operator.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(operator, "Open Field Console").click();
  await operator.getByRole("combobox", { name: "Select robot" }).selectOption("bravo");
  await operator.waitForURL(operatorUrl + "/robots/bravo");
  await button(operator, "Observe").click();
  await button(operator, "Track target").click();
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  await button(bravo, "Modules").click();
  await worker.locator("summary").click();
  await button(worker, "Start worker").click();
  await expect(worker.locator(".module-runtime")).toHaveText("Ready", { timeout: 45000 });
  const pid = (await overview()).worker.pid;
  report.peer.before = (await state("alpha")).camera.frame_id;

  step = "preview a real mask and stop its simulator through Admin";
  report.original = await preview();
  const { id, revision } = report.original;
  const payload = { revision, candidate: report.original.preview.selected };
  const stopped = await simulator("stop", "Stop simulator");
  await expect.poll(async () => (await state("bravo")).camera.available, { timeout: 8000 }).toBe(false);
  report.offline = await state("bravo");
  report.beforeApproval = await session(id);
  expect(report.beforeApproval.status).toBe("preview_ready");
  expect((await overview()).worker.pid).toBe(pid);

  step = "check whether approval can be submitted with no camera";
  report.approvalEnabled = await approve.isEnabled();
  let response;
  if (report.approvalEnabled) {
    const posted = operator.waitForResponse(r => r.request().method() === "POST" &&
      r.url() === sessionUrl(id) + "/start", { timeout: 5000 });
    await approve.click();
    response = await posted;
  } else {
    // Independent server-side check with the same paired operator session.
    response = await operator.request.post(sessionUrl(id) + "/start", { data: payload });
  }
  report.offlineApproval = { status: response.status(), response: await response.json() };
  report.afterApproval = await session(id);
  await shot(operator, "offline");
  report.stopOperation = await finishOperation(stopped.id);
  await expect.poll(async () => (await state("alpha")).camera.frame_id).not.toBe(report.peer.before);
  report.peer.during = (await state("alpha")).camera.frame_id;
  expect(scope(report.peer.during)).toBe(scope(report.peer.before));

  step = "restart Bravo and explicitly select from its new camera session";
  const started = await simulator("start", "Start simulator");
  report.startOperation = await finishOperation(started.id);
  await expect.poll(async () => {
    const camera = (await state("bravo")).camera;
    return camera.fresh && scope(camera.frame_id) !== scope(report.original.anchor.frame_id);
  }, { timeout: 20000 }).toBe(true);
  await expect(button(operator, "New target")).toBeEnabled();
  report.oldTerminal = await session(id);
  expect(["failed", "interrupted", "stopped"]).toContain(report.oldTerminal.status);
  const oldStart = await operator.request.post(sessionUrl(id) + "/start", { data: payload });
  expect(oldStart.ok()).toBe(false);
  await button(operator, "New target").click();
  report.replacement = await preview();
  expect(report.replacement.id).not.toBe(id);
  expect(scope(report.replacement.anchor.frame_id)).not.toBe(scope(report.original.anchor.frame_id));
  await shot(operator, "replacement");
  await button(operator, "Stop tracking").click();
  await expect.poll(async () => (await session(report.replacement.id)).status).toBe("stopped");
  await button(worker, "Stop worker").click();
  await expect(worker.locator(".module-runtime")).toHaveText("Off");
  expect((await state("bravo")).control.armed).toBe(false);
  expect((await state("alpha")).control.armed).toBe(false);
  expect(report.pageErrors).toHaveLength(0);

  step = "verify offline approval was blocked before any model work";
  expect(report.approvalEnabled).toBe(false);
  expect(report.offlineApproval.status).toBe(503);
  expect(report.offlineApproval.response.error.code).toBe("TRACKING_CAMERA_UNAVAILABLE");
  expect(report.afterApproval.observations).toHaveLength(0);
  expect(report.oldTerminal.observations).toHaveLength(0);
} catch (error) {
  report.failure = { step, message: String(error) };
  await shot(operator, "failure").catch(() => {});
  throw error;
} finally {
  try {
    await writeFleetReport(artifacts + "/tracking-source-restart.json", report);
  } finally {
    await browser.close();
  }
}
