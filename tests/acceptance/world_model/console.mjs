import { chromium, expect } from "../../../web/node_modules/@playwright/test/index.mjs";
import { writeFileSync, mkdirSync, appendFileSync } from "node:fs";

export function verifyUploads(receipts) {
  expect(receipts.length).toBeGreaterThan(0);
  for (const receipt of receipts) {
    expect(receipt.transport).toBe("jpeg-v1");
    expect(receipt.jpeg_sha256).toMatch(/^[0-9a-f]{64}$/);
    expect(receipt.jpeg_bytes).toBeGreaterThan(0);
    expect(receipt.worker_ms).toBeGreaterThanOrEqual(0);
    const timing = receipt.transport_timing;
    expect(typeof timing.connection_reused).toBe("boolean");
    expect(timing.wait_headers_ms).toBeGreaterThan(0);
    expect(timing.wait_headers_ms).toBeLessThanOrEqual(receipt.step_ms + 0.1);
  }
}

export async function verifyPausedRate(page, api, paused) {
  const { active_seconds, integrated_fps, integrated_frames, stream_state } = paused.local;
  expect(stream_state).toBe("paused");
  expect(active_seconds).toBeGreaterThan(0);
  const receipts = (await api("/world-model/stream/receipts")).receipts;
  const count = receipts.filter((r) => r.outcome === "INTEGRATED").length;
  expect(count).toBe(integrated_frames);
  expect(integrated_fps).toBeCloseTo(count / active_seconds, 6);
  const metrics = page.getByLabel("3D World metrics");
  await expect(metrics).toContainText("Map average " + integrated_fps.toFixed(2) + " FPS", { timeout: 12000 });
  await expect(metrics).toContainText("Worker compute " + paused.worker.fps.toFixed(1) + " FPS");
  await expect(page.getByText(/^RGB · [0-9.]+ FPS$/)).toBeVisible();
  const latest = (await api()).local;
  expect(latest.active_seconds).toBe(active_seconds);
  expect(latest.integrated_fps).toBe(integrated_fps);
}

export async function inspectRender(page) {
  const panel = page.getByLabel("Interactive 3DGS Render Viewport");
  const image = panel.locator("img");
  await expect(image).toBeVisible();
  await expect(panel.getByText("Rendering…")).toHaveCount(0, { timeout: 15000 });
  await image.evaluate((el) => el.decode());
  await image.scrollIntoViewIfNeeded();
  await expect(image).toBeInViewport({ ratio: 0.999 });
  await expect(image).toHaveCSS("object-fit", "contain");
}

export async function inspectTopDown(page, button, path) {
  await button("Top-Down").click();
  const canvas = page.getByLabel("3D World Map Canvas");
  await canvas.scrollIntoViewIfNeeded();
  await expect(canvas).toBeInViewport({ ratio: 0.999 });
  await expect(page.locator(".world-canvas-legend")).toBeInViewport({ ratio: 1 });
  await page.screenshot({ path });
}

export async function openBrowser(base, output) {
  mkdirSync(output);
  const browser = await chromium.launch({ args: ["--disable-gpu"] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 990 } });
  page.setDefaultTimeout(30000);
  const button = (name) => page.locator(".world-model-shell").getByRole("button", { name, exact: true });
  const evidence = (name, value) => writeFileSync(output + "/" + name + ".json", JSON.stringify(value, null, 2));
  const errors = [];
  page.on("pageerror", (err) => errors.push(String(err)));
  page.on("response", (r) => {
    if (r.url().includes("/api/world-model/")) {
      appendFileSync(output + "/http.jsonl", JSON.stringify({ at: Date.now(), path: new URL(r.url()).pathname,
        status: r.status(), method: r.request().method() }) + "\n");
    }
  });
  const api = async (path = "/world-model") => {
    const r = await page.request.get(base + "/api" + path);
    try {
      if (!r.ok()) throw Error(path + " failed " + r.status());
      return await r.json();
    } finally {
      await r.dispose();
    }
  };
  const until = async (read, ready, description, timeout = 25000) => {
    const deadline = Date.now() + timeout;
    let result;
    do {
      result = await read();
      if (ready(result)) return result;
      await page.waitForTimeout(175);
    } while (Date.now() < deadline);
    evidence("timeout", result);
    throw Error("Timed out waiting for " + description);
  };
  const action = async (name, path, expected = 200) => {
    const event = page.waitForResponse((r) => r.url().endsWith("/world-model/" + path) &&
      r.request().method() === "POST", { timeout: 70000 });
    await button(name).click({ timeout: 65000 });
    const result = await event;
    const json = await result.json();
    expect(result.status(), JSON.stringify(json).slice(0, 400)).toBe(expected);
    return json;
  };
  const snapshot = async (name) => {
    const status = await api();
    evidence(name, status);
    evidence(name + "-receipts", await api("/world-model/stream/receipts"));
    await page.screenshot({ path: output + "/" + name + ".png" });
    const { integrated_frames, submitted_frames, stream_state, last_error } = status.local;
    console.log(name, { integrated_frames, submitted_frames, stream_state, last_error,
      keyframes: status.worker.world_keyframes, gaussians: status.worker.gaussians });
    return status;
  };
  const ready = (ov) => ov.local.integrated_frames >= 2 && ov.worker.gaussians > 0;
  const agent = (ov) => ov.worker.sessions[ov.local.default_agent_id];
  return { browser, page, button, action, evidence, api, until, snapshot, ready, agent, errors };
}
