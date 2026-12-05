import { execFile } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdir, writeFile } from "node:fs/promises";
import { promisify } from "node:util";
import { artifacts, button, chromium, credential, expect, openWorkspaceTool, operatorUrl } from "../support/browser.mjs";

export const robotApi = id => `${operatorUrl}/api/robots/${id}`;
export const screen = { width: 900, height: 420 };
export const digest = bytes => createHash("sha256").update(bytes).digest("hex");
export const photo = page => page.getByRole("img", { name: "External phone camera", exact: true });
export const absent = page => page.getByText("No external camera", { exact: true });
export const producer = page => button(page, "Share this phone camera");
const cameraCode = credential("scout", "pairing-code.txt");

export async function json(page, url) {
  const response = await page.request.get(url);
  try {
    expect(response.ok(), await response.text()).toBe(true);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

export async function openRobot(page, target) {
  const selector = page.getByRole("combobox", { name: "Select robot" });
  if (await selector.inputValue() !== target) await selector.selectOption(target);
  await page.waitForURL(`${operatorUrl}/robots/${target}`);
  await button(page, "Observe").click();
  const observer = page.getByRole("heading", { name: "Phone observer", exact: true });
  if (!await observer.isVisible()) {
    const tools = page.locator('.workspace-tabs[aria-label="Observe tools"]');
    await expect(tools).toBeVisible();
    await openWorkspaceTool(tools, "Phone camera");
  }
  await expect(observer).toBeVisible();
}

export async function openConsole(page, target) {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(cameraCode);
  const paired = page.waitForResponse(response => response.url() === operatorUrl + "/api/session" &&
    response.request().method() === "POST");
  const submittedAt = performance.now();
  await button(page, "Open Field Console").click();
  const result = await paired;
  const acknowledgedAt = performance.now();
  expect(result.status()).toBe(200);
  const maxAge = Number(/max-age=(\d+)/i.exec(await result.headerValue("set-cookie"))?.[1]);
  await openRobot(page, target);
  return { submittedAt, acknowledgedAt, maxAge };
}

export async function captureClip(page) {
  const frames = [];
  const directory = artifacts + "/observer-input";
  await mkdir(directory);
  const sourceUrl = robotApi("charlie");
  for (let index = 0; index < 8; index++) {
    let frameId;
    await expect.poll(async () => {
      const state = await json(page, sourceUrl + "/state");
      frameId = state.camera.frame_id;
      return state.camera.fresh && frameId !== frames.at(-1)?.id;
    }).toBe(true);
    const response = await page.request.get(sourceUrl + "/frame.jpg?id=" + encodeURIComponent(frameId));
    try {
      expect(response.ok()).toBe(true);
      expect(response.headers()["x-frame-id"]).toBe(frameId);
      const bytes = await response.body();
      const file = String(index).padStart(2, "0") + ".jpg";
      await writeFile(directory + "/" + file, bytes);
      frames.push({ id: frameId, file, sha256: digest(bytes), captured_at: response.headers()["x-captured-at"] });
    } finally {
      await response.dispose();
    }
  }
  const clip = directory + "/charlie.y4m";
  await promisify(execFile)("ffmpeg", ["-loglevel", "error", "-framerate", "5", "-i", directory + "/%02d.jpg",
    "-vf", "scale=in_range=full:out_range=limited,format=yuv420p", "-f", "yuv4mpegpipe", clip], { timeout: 10000 });
  return { clip, frames };
}

export const launchPublisher = clip => chromium.launch({ args: [
  "--disable-gpu", "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
  "--use-file-for-fake-video-capture=" + clip,
] });
