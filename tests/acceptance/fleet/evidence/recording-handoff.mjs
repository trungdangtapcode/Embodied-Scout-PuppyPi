import { createHash } from "node:crypto";
import { join } from "node:path";
import { renderedJpegDigest } from "../../common/rendered-jpeg.mjs";
import { artifacts, button, chromium, credential, expect, operatorUrl } from "../support/browser.mjs";
import { writeFleetReport } from "../support/report.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const viewport = { width: 1200, height: 720 };
const a = await browser.newPage({ viewport });
const b = await browser.newPage({ viewport });
const report = { stages: [] };
const save = () => writeFleetReport(join(artifacts, "recording-handoff.json"), report);
const tools = page => page.getByRole("dialog", { name: "Camera tools" });
const api = (id, path) => operatorUrl + `/api/robots/${id}${path}`;
const recordPath = id => `/recordings/${id}`;

async function record(name, detail) {
  report.stages.push({ name, ...detail });
  await save();
}

async function read(page, robot, path) {
  const response = await page.request.get(api(robot, path), { timeout: 4500 });
  try {
    expect(response.status()).toBe(200);
    if (path === "/recordings") expect(response.headers()["cache-control"]).toBe("no-store");
    if (response.headers()["content-type"] === "image/jpeg") {
      return createHash("sha256").update(await response.body()).digest("hex");
    }
    return await response.json();
  } finally {
    await response.dispose();
  }
}

async function pair(page) {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
}

async function select(page, id) {
  await page.bringToFront();
  if (await tools(page).isVisible()) await button(tools(page), "Close").click();
  const picker = page.getByRole("combobox", { name: "Select robot" });
  await picker.selectOption(id);
  await page.waitForURL(operatorUrl + `/robots/${id}`);
  await button(page, "Drive").click();
  await expect.poll(() => page.getByAltText("Robot camera view").evaluate(image => image.naturalWidth)).toBeGreaterThan(0);
  await expect(button(page, "Arm controls")).toBeEnabled();
}

async function openTools(page) {
  await page.bringToFront();
  if (!await tools(page).isVisible()) await button(page, "Camera tools").click();
  await expect(tools(page)).toBeVisible();
}

async function command(page, label, url, status) {
  await openTools(page);
  const reply = page.waitForResponse(response => response.url() === url && response.request().method() === "POST");
  await button(tools(page), label).click();
  const received = await reply;
  expect(received.status()).toBe(status);
  return received.json();
}

async function start(page, robot) {
  const { id } = await command(page, "Record session", api(robot, "/recordings"), 201);
  await expect.poll(async () => (await read(page, robot, recordPath(id))).samples.length).toBeGreaterThan(1);
  return id;
}

async function finish(page, robot, id) {
  await command(page, "Finish recording", api(robot, recordPath(id) + "/stop"), 200);
  await expect.poll(async () => (await read(page, robot, recordPath(id))).status).toBe("completed");
}

async function observerControl(observer, owner, id) {
  await openTools(observer);
  const offered = button(tools(observer), "Finish recording").or(button(tools(observer), "Recording by another operator"));
  await expect(offered).toBeVisible();
  const ui = { label: (await offered.textContent()).trim(), enabled: await offered.isEnabled() };
  const [view, ownerView] = await Promise.all([
    read(observer, "alpha", "/recordings"), read(owner, "alpha", "/recordings"),
  ]);
  expect(view.active_id).toBe(id);
  expect(ownerView.active_id).toBe(id);
  const rejected = await observer.request.post(api("alpha", recordPath(id) + "/stop"));
  try {
    const result = await rejected.json();
    await record("Two paired operators saw the same Alpha recording", {
      id, ui, hostStatus: rejected.status(), errorCode: result.error?.code,
      observerCanFinish: view.can_finish_active, ownerCanFinish: ownerView.can_finish_active,
    });
    await observer.screenshot({ path: join(artifacts, "recording-observer.png") });
    expect(rejected.ok()).toBe(false);
    expect(result.error.code).toBe("RECORDING_OWNER");
    expect((await read(observer, "alpha", "/recordings")).active_id).toBe(id);
    expect(ui).toEqual({ label: "Recording by another operator", enabled: false });
    expect(view.can_finish_active).toBe(false);
    expect(ownerView.can_finish_active).toBe(true);
  } finally {
    await rejected.dispose();
  }
}

let step = "pair both operators and start recording on Alpha";
try {
  await pair(a);
  await select(a, "alpha");
  await pair(b);
  await select(b, "alpha");
  const alpha = await start(a, "alpha");
  const firstAlpha = (await read(a, "alpha", recordPath(alpha))).samples[0];
  const alphaImage = await read(a, "alpha", recordPath(alpha) + "/frames/0");

  step = "offer only viewing controls to the second paired operator";
  await observerControl(b, a, alpha);
  await b.setViewportSize({ width: 667, height: 375 });
  const landscape = button(tools(b), "Recording by another operator");
  await expect(landscape).toBeInViewport({ ratio: 1 });
  await expect(landscape).toBeDisabled();
  await b.screenshot({ path: join(artifacts, "recording-observer-landscape.png") });
  await record("The observer label fitted the landscape browser viewport", { viewport: b.viewportSize() });
  await b.setViewportSize(viewport);

  step = "start Bravo while the original Alpha camera is still being recorded";
  const beforeSwitch = (await read(b, "alpha", recordPath(alpha))).samples.length;
  await select(a, "bravo");
  const bravo = await start(a, "bravo");
  expect(bravo).not.toBe(alpha);
  await expect.poll(async () => (await read(b, "alpha", recordPath(alpha))).samples.length).toBeGreaterThan(beforeSwitch);
  expect((await read(b, "alpha", "/recordings")).active_id).toBe(alpha);
  const bravoSample = (await read(a, "bravo", recordPath(bravo))).samples[0];
  const bravoSource = bravoSample.frame_id.split(":")[0];
  const alphaSource = firstAlpha.frame_id.split(":")[0];
  expect(bravoSource).not.toBe(alphaSource);
  expect((await read(a, "bravo", "/state")).camera.frame_id.split(":")[0]).toBe(bravoSource);
  expect((await read(b, "alpha", "/state")).camera.frame_id.split(":")[0]).toBe(alphaSource);
  await record("Alpha kept sampling after A switched and began recording Bravo", { alpha, bravo, alphaSource, bravoSource });

  step = "return to Alpha, finish the original recording and reopen its exact image";
  const beforeAlphaFinish = (await read(a, "bravo", recordPath(bravo))).samples.length;
  await select(a, "alpha");
  await finish(a, "alpha", alpha);
  await button(tools(a), "Close").click();
  await button(a, "Replay").click();
  const replay = a.getByAltText("Recorded source frame");
  await expect(replay).toHaveAttribute("data-source-url", `/api/robots/alpha/recordings/${alpha}/frames/0`);
  expect(await renderedJpegDigest(replay)).toBe(alphaImage);
  await expect.poll(async () => (await read(a, "bravo", recordPath(bravo))).samples.length).toBeGreaterThan(beforeAlphaFinish);
  expect((await read(a, "bravo", "/recordings")).active_id).toBe(bravo);
  await record("A finished Alpha and reopened the exact JPEG while Bravo kept recording", { alpha, bravo, alphaImage });

  step = "let B start Alpha and observe the updated owner from the same A browser";
  const successor = await start(b, "alpha");
  expect(successor).not.toBe(alpha);
  await observerControl(a, b, successor);
  await select(a, "bravo");
  await finish(a, "bravo", bravo);
  expect((await read(b, "alpha", "/recordings")).active_id).toBe(successor);
  await finish(b, "alpha", successor);
  const other = await a.request.get(api("bravo", recordPath(alpha) + "/frames/0"));
  try {
    expect(other.status()).toBe(404);
  } finally {
    await other.dispose();
  }
  for (const robot of ["alpha", "bravo", "charlie"]) {
    expect((await read(a, robot, "/state")).control.armed).toBe(false);
    expect((await read(a, robot, "/recordings")).active_id).toBeNull();
  }
  await record("B acquired the next Alpha recording and both robots finished independently", { alpha, successor, bravo });
} catch (error) {
  report.failure = { step, message: String(error) };
  await Promise.allSettled([a.screenshot({ path: join(artifacts, "recording-handoff-owner.png") }),
    b.screenshot({ path: join(artifacts, "recording-handoff-observer.png") })]);
  throw error;
} finally {
  await save();
  await browser.close();
}
