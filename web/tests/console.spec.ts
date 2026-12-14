import { test, expect, type Page } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import vietnamese from "../src/shared/locales/vi.json" with { type: "json" };
import type { SceneAnalysis } from "../src/features/memory/roomTypes";

async function enter(page: Page) {
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await expect(page.getByRole("heading", { name: "Observe", level: 1, exact: true })).toBeVisible();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await expect(page.getByText("Ready to observe")).toBeVisible();
}

test("a paired HTTP console outside loopback opens Drive", async ({ playwright }) => {
  const browser = await playwright.chromium.launch({
    args: ["--host-resolver-rules=MAP scout.test 127.0.0.1", "--no-proxy-server"],
  });
  try {
    const page = await browser.newPage({ baseURL: "http://scout.test:18766" });
    await enter(page);
    expect(await page.evaluate(() => isSecureContext)).toBe(false);
    await page.getByRole("button", { name: "Drive", exact: true }).click();
    await expect(page.getByRole("button", { name: "Arm controls", exact: true })).toBeEnabled();
  } finally {
    await browser.close();
  }
});

test("landscape controls and camera fit together and issue actual drive input", async ({
  page,
}) => {
  await page.setViewportSize({ width: 900, height: 420 });
  await enter(page);
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  for (const name of ["Forward", "Reverse", "Turn left", "Turn right", "Arm controls", "STOP"]) {
    await expect(page.getByRole("button", { name, exact: true })).toBeInViewport({ ratio: 1 });
  }
  await expect(page.getByAltText("Robot camera view")).toBeInViewport();
  await page.getByRole("button", { name: "Arm controls", exact: true }).click();
  const forward = page.getByRole("button", { name: "Forward", exact: true });
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  await expect
    .poll(async () => (await (await page.request.get("/api/state")).json()).control.command.vx_cm_s)
    .toBeGreaterThan(0);
  await page.mouse.up();
  await page.getByRole("button", { name: "STOP", exact: true }).click();
  await expect(forward).toBeDisabled();
  await page.screenshot({ path: "../runs/mobile-preview/phone-control-landscape.png" });
});

for (const viewport of [
  { width: 900, height: 420 },
  { width: 667, height: 375 },
]) {
  test(`field instrument preserves whole-frame view and authority at ${viewport.width}px`, async ({
    page,
  }) => {
    await page.setViewportSize(viewport);
    await enter(page);
    await page.getByRole("button", { name: "Drive", exact: true }).click();
    for (const name of [
      "Forward",
      "Reverse",
      "Turn left",
      "Turn right",
      "Arm controls",
      "STOP",
      "Source",
    ]) {
      const button = page.getByRole("button", { name, exact: true });
      await expect(button).toBeInViewport({ ratio: 1 });
      const bounds = await button.boundingBox();
      expect(bounds!.height).toBeGreaterThanOrEqual(44);
      expect(bounds!.width).toBeGreaterThanOrEqual(44);
    }
    const image = page.getByAltText("Robot camera view");
    await expect(image).toHaveCSS("object-fit", "contain");
    expect(await page.evaluate(() => document.documentElement.scrollHeight <= innerHeight)).toBe(
      true,
    );
    if (viewport.width === 900) {
      const area = () =>
        image.evaluate((node: HTMLImageElement) => {
          const r = node.getBoundingClientRect();
          const scale = Math.min(r.width / node.naturalWidth, r.height / node.naturalHeight);
          return node.naturalWidth * node.naturalHeight * scale * scale;
        });
      // Mission tools consume one row; whole-frame area still exceeds old 266x200.
      await expect.poll(area).toBeGreaterThan(70_000);
    }
    await page.getByRole("button", { name: "Arm controls", exact: true }).click();
    const forward = page.getByRole("button", { name: "Forward", exact: true });
    await expect(forward).toBeEnabled();
    await forward.hover();
    await page.mouse.down();
    await expect
      .poll(
        async () => (await (await page.request.get("/api/state")).json()).control.command.vx_cm_s,
      )
      .toBeGreaterThan(0);
    // Mouse PointerEvents use id 1. An unspecified synthetic id 0 does not
    // represent cancellation of the browser-owned active pointer.
    await forward.dispatchEvent("pointercancel", { pointerId: 1 });
    await expect
      .poll(
        async () => (await (await page.request.get("/api/state")).json()).control.command.vx_cm_s,
      )
      .toBe(0);
    await page.mouse.up();
    await page.getByRole("button", { name: "Source", exact: true }).click();
    await expect(page.getByRole("dialog", { name: "Source and implementation" })).toBeVisible();
    await expect
      .poll(async () => (await (await page.request.get("/api/state")).json()).control.armed)
      .toBe(false);
    await expect(page.getByRole("dialog")).toContainText("Scripted Python/OpenCV scene");
    await page.getByRole("button", { name: "Close", exact: true }).click();
    await expect(forward).toBeDisabled();
    expect(await page.evaluate(() => scrollY)).toBe(0);
    await page.screenshot({
      path: `../runs/field-instrument-2026-11-03/synthetic-${viewport.width}.png`,
    });
  });
}

test("English default ignores browser locale; explicit localization persists and disarms control", async ({
  browser,
}) => {
  const context = await browser.newContext({
    locale: "vi-VN",
    viewport: { width: 390, height: 844 },
  });
  try {
    const page = await context.newPage();
    await page.goto("/");
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await expect(page.getByRole("heading", { name: "Pair with PuppyPi" })).toBeVisible();
    await page.getByRole("combobox", { name: "Language" }).selectOption("vi");
    await expect(page.locator("html")).toHaveAttribute("lang", "vi");
    await page.getByLabel(vietnamese["Pairing code"]).fill("synthetic-browser-test");
    await page.getByRole("button", { name: vietnamese["Open Field Console"] }).click();
    await expect(page.getByRole("button", { name: vietnamese.Memory, exact: true })).toBeVisible();
    await page.reload();
    await expect(page.getByRole("button", { name: vietnamese.Memory, exact: true })).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("lang", "vi");
    await page.getByRole("button", { name: vietnamese["Console settings"], exact: true }).click();
    await page.getByRole("combobox", { name: vietnamese.Language }).selectOption("en");
    await page.getByRole("button", { name: "Close", exact: true }).click();
    await page.getByRole("button", { name: "Drive", exact: true }).click();
    await page.getByRole("button", { name: "Arm controls" }).click();
    await expect(page.getByRole("button", { name: "Forward", exact: true })).toBeEnabled();
    await page.getByRole("button", { name: "Console settings", exact: true }).click();
    await page.getByRole("combobox", { name: "Language" }).selectOption("vi");
    await page.getByRole("button", { name: vietnamese.Close, exact: true }).click();
    await expect(
      page.getByRole("button", { name: vietnamese.Forward, exact: true }),
    ).toBeDisabled();
    await expect
      .poll(async () => (await (await page.request.get("/api/state")).json()).control.armed)
      .toBe(false);
    await page.getByRole("button", { name: vietnamese["Console settings"], exact: true }).click();
    await page.getByRole("combobox", { name: vietnamese.Language }).selectOption("en");
    await page.getByRole("button", { name: "Close", exact: true }).click();
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await page.reload();
    await expect(page.getByRole("button", { name: "Memory", exact: true })).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
  } finally {
    await context.close();
  }
});

test("desktop library, evidence assessment, portable export and screenshots", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await enter(page);
  await page.getByText("Evidence notebook and activity", { exact: true }).click();
  await page.getByRole("button", { name: "Load demo data" }).click();
  await expect(page.locator(".memory-count strong")).toHaveText("3");
  await mkdir("../runs/mobile-preview", { recursive: true });
  await page.getByLabel("Dismiss notification").click();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: "../runs/mobile-preview/desktop-monitor.png", fullPage: true });
  await page.getByRole("button", { name: "Missions", exact: true }).click();
  await page.getByRole("button", { name: "Checklists", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Workbench readiness" })).toBeVisible();
  const downloaded = page.waitForEvent("download");
  await page.getByLabel("Download report ZIP").click();
  expect((await downloaded).suggestedFilename()).toMatch(/puppypi-report-.*\.zip/);
  await page.getByRole("combobox", { name: "Object", exact: true }).selectOption({ index: 1 });
  await page.getByRole("button", { name: "Capture & record" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Image and operator assertion saved." }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Assess", exact: true }).click();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: "../runs/mobile-preview/desktop-inspect.png", fullPage: true });
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await page.getByRole("button", { name: "Library", exact: true }).click();
  await page.locator(".object-card").first().click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.getByText("Observation history", { exact: true })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.getByRole("button", { name: "Upload references", exact: true }).click();
  await page.getByLabel("Object name", { exact: true }).fill("Browser taught crop");
  const objects = await (await page.request.get("/api/objects")).json();
  const crop = await (
    await page.request.get("/api/evidence/" + objects[0].references[0].image_sha)
  ).body();
  await page
    .locator("input[type=file]")
    .setInputFiles({ name: "crop.png", mimeType: "image/png", buffer: crop });
  await page.getByRole("button", { name: "Save to library" }).click();
  await expect(page.getByRole("heading", { name: "Browser taught crop" })).toBeVisible();
  expect(errors).toEqual([]);
});

test("hold to drive, release to zero, blur disarms and reconnect stays locked", async ({
  page,
}) => {
  await enter(page);
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  await page.getByRole("button", { name: "Arm controls" }).click();
  const forward = page.getByRole("button", { name: "Forward", exact: true });
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  await expect
    .poll(async () => (await (await page.request.get("/api/state")).json()).control.command.vx_cm_s)
    .toBeGreaterThan(0);
  await page.mouse.up();
  await expect
    .poll(async () => (await (await page.request.get("/api/state")).json()).control.command.vx_cm_s)
    .toBe(0);
  await page.evaluate(() => window.dispatchEvent(new Event("blur")));
  await expect(forward).toBeDisabled();
  await expect
    .poll(async () => (await (await page.request.get("/api/state")).json()).control.armed)
    .toBe(false);
  await page.getByRole("button", { name: "Arm controls" }).click();
  await expect(forward).toBeEnabled();
  await page.getByRole("button", { name: "STOP", exact: true }).click();
  await expect(forward).toBeDisabled();
  const liveCamera = page.locator(".camera-image");
  const frameArea = await liveCamera.boundingBox();
  await page.context().setOffline(true);
  await expect(page.getByText("Host disconnected.", { exact: false })).toBeVisible();
  expect(await liveCamera.boundingBox()).toEqual(frameArea);
  await page.context().setOffline(false);
  await expect(page.getByRole("button", { name: "Arm controls" })).toBeEnabled();
  await expect(forward).toBeDisabled();
});

test("phone layout, camera, inspector and static-only offline cache", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.addInitScript(() => {
    const frames = new Set<string>();
    Object.assign(window, { delayedCameraFrames: frames });
    window.addEventListener("puppypi-camera-painted", (event) => {
      frames.add((event as CustomEvent).detail.frame_id);
    });
  });
  // Actual synthetic-server JPEGs, delayed beyond its capture period. A new
  // status must not abort every image or revoke the URL still on screen.
  let delayedReads = 0;
  let completedDelayedReads = 0;
  await page.route("**/api/frame.jpg?*", async (route) => {
    // Bound this fault injection and drain it before removing the route.
    if (++delayedReads > 4) return route.continue();
    const response = await route.fetch();
    await new Promise((resolve) => setTimeout(resolve, 350));
    await route.fulfill({ response });
    completedDelayedReads++;
  });
  await enter(page);
  await expect
    .poll(
      () =>
        page.evaluate(
          () =>
            (window as unknown as { delayedCameraFrames: Set<string> }).delayedCameraFrames.size,
        ),
      { timeout: 10000 },
    )
    .toBeGreaterThan(3);
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  await page.getByRole("button", { name: "Arm controls", exact: true }).click();
  await expect(page.getByRole("button", { name: "Forward", exact: true })).toBeEnabled();
  await page.getByRole("button", { name: "STOP", exact: true }).click();
  await expect.poll(() => completedDelayedReads).toBe(4);
  await page.unrouteAll({ behavior: "wait" });
  await page.getByRole("button", { name: "Observe", exact: true }).click();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: "../runs/mobile-preview/phone-monitor.png" });
  for (const name of ["Drive", "Missions", "Memory", "Replay"]) {
    await page.getByRole("button", { name, exact: true }).click();
    await page.evaluate(() => window.scrollTo(0, 0));
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
      true,
    );
    await expect(page.getByRole("button", { name: "STOP", exact: true })).toBeInViewport();
    if (name === "Missions")
      await page.screenshot({ path: "../runs/mobile-preview/phone-inspect.png" });
    if (name === "Drive") {
      await expect(page.getByRole("button", { name: "Forward", exact: true })).toBeInViewport();
      await expect(page.getByAltText("Robot camera view")).toBeInViewport();
      await page.screenshot({ path: "../runs/mobile-preview/phone-control.png" });
    }
  }
  await page.evaluate(() => navigator.serviceWorker.ready);
  const cached = await page.evaluate(async () => {
    const keys = await caches.keys();
    return (
      await Promise.all(
        keys.map(async (key) => (await (await caches.open(key)).keys()).map((r) => r.url)),
      )
    ).flat();
  });
  expect(cached.length).toBeGreaterThan(0);
  expect(cached.some((path) => path.includes("/api/"))).toBe(false);
});

test("room memory links suggestions, confirmed sightings and conservative temporal answers", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await enter(page);
  await page.request.post("/api/demo");
  await page.reload();
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await page.getByRole("button", { name: "Room memory", exact: true }).click();
  await page.getByText("Operator assertions and appearance baseline", { exact: true }).click();
  await expect(page.getByRole("heading", { name: "Room memory", exact: true })).toBeVisible();
  const firstResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/room/analyses") && response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Analyze current view" }).click();
  const first: SceneAnalysis = await (await firstResponse).json();
  expect(first.candidates.length).toBeGreaterThan(0);
  const crop = await page.request.get(`/api/evidence/${first.candidates[0].crop_image_sha}`);
  const enrollment = await page.request.post("/api/objects", {
    multipart: {
      name: "Temporal browser case",
      files: { name: "reference.png", mimeType: "image/png", buffer: await crop.body() },
    },
  });
  expect(enrollment.ok()).toBe(true);
  const object = await enrollment.json();
  await page.reload();
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await page.getByRole("button", { name: "Room memory", exact: true }).click();
  await page.getByText("Operator assertions and appearance baseline", { exact: true }).click();
  const analysisResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/room/analyses") && response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Analyze current view" }).click();
  const analysis: SceneAnalysis = await (await analysisResponse).json();
  await page.getByLabel("Observed region", { exact: true }).fill("Browser shelf");
  await page.getByLabel("Candidate object 1", { exact: true }).selectOption(object.id);
  await page.getByRole("button", { name: "Confirm sighting", exact: true }).first().click();
  await expect(page.getByRole("button", { name: "Sighting recorded", exact: true })).toBeVisible();
  await page.getByText("Operator assertions and appearance baseline", { exact: true }).click();
  await page.getByText("Recorded sightings and queries", { exact: true }).click();
  await page.getByRole("combobox", { name: "Object", exact: true }).selectOption(object.id);
  await page.getByRole("button", { name: "Ask from evidence" }).click();
  await expect(
    page.getByLabel("Room answer").getByText("Supported", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByLabel("Room answer").getByText("Browser shelf", { exact: true }),
  ).toBeVisible();
  await expect(page.getByLabel("Room answer")).toContainText("Operator assertion");
  await page.getByRole("combobox", { name: "Question", exact: true }).selectOption("stayed_at");
  await page.getByLabel("Region", { exact: true }).fill("Browser shelf");
  await expect.poll(() => Date.now() - Date.parse(analysis.captured_at)).toBeGreaterThan(1100);
  await page.getByRole("button", { name: "Use latest hour" }).click();
  await page.getByRole("button", { name: "Ask from evidence" }).click();
  await expect(page.getByLabel("Room answer").getByText("Unknown", { exact: true })).toBeVisible();
  await expect(page.getByLabel("Room answer")).toContainText(
    "Separate observations cannot establish",
  );
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download answer" }).click();
  expect((await download).suggestedFilename()).toMatch(/^room-answer-/);
  await mkdir("../runs/room-preview", { recursive: true });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: "../runs/room-preview/desktop-room.png", fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: "../runs/room-preview/phone-room.png", fullPage: false });
  await page.locator(".room-answer").scrollIntoViewIfNeeded();
  await page.screenshot({ path: "../runs/room-preview/phone-answer.png" });
  await page.reload();
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await page.getByRole("button", { name: "Room memory", exact: true }).click();
  await page.getByText("Recorded sightings and queries", { exact: true }).click();
  await page.getByText("Saved answers", { exact: true }).click();
  await page
    .getByRole("button", { name: "Temporal browser case Stayed throughout a time range" })
    .first()
    .click();
  await expect(page.getByLabel("Room answer").getByText("Unknown", { exact: true })).toBeVisible();
  expect(errors).toEqual([]);
  const memory = await (await page.request.get("/api/room")).json();
  expect(
    memory.timeline.some(
      (row: { provenance: { scene_analysis_id?: string } }) =>
        row.provenance.scene_analysis_id === analysis.id,
    ),
  ).toBe(true);
});

test("recorded-memory captures queue without a worker, cancel and survive reload", async ({
  page,
}) => {
  await enter(page);
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await page.getByRole("button", { name: "Room memory", exact: true }).click();
  const memory = page.getByRole("region", { name: "Mind Palace memory", exact: true });
  await expect(memory.getByText("Worker unavailable", { exact: true })).toBeVisible();
  await memory.getByText("Register a viewpoint", { exact: true }).click();
  await memory.getByLabel("Region name", { exact: true }).fill("Browser region");
  await memory.getByLabel("Viewpoint name", { exact: true }).fill("Front");
  await memory.getByRole("button", { name: "Save viewpoint", exact: true }).click();
  await memory.locator("summary", { hasText: "Create an episode" }).click();
  await memory.getByLabel("New episode name", { exact: true }).fill("Browser memory episode");
  await memory.getByRole("button", { name: "Create episode", exact: true }).click();
  await expect(
    memory.getByRole("button", { name: "Capture displayed frame", exact: true }),
  ).toBeEnabled();
  await memory.getByRole("button", { name: "Capture displayed frame", exact: true }).click();
  const result = memory.getByRole("region", { name: "Mind Palace result", exact: true });
  await expect(result.getByText("queued", { exact: true })).toBeVisible();
  await result.getByRole("button", { name: "Cancel job", exact: true }).click();
  await expect(result.getByText("cancelled", { exact: true })).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await page.getByRole("button", { name: "Room memory", exact: true }).click();
  await memory.getByRole("button", { name: "Execution history", exact: true }).click();
  await expect(page.getByText("Saved memory captures", { exact: false })).toBeVisible();
  await expect(
    page
      .getByRole("region", { name: "Mind Palace result", exact: true })
      .getByText("cancelled", { exact: true }),
  ).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    .toBe(true);
  await page.screenshot({ path: "../runs/mobile-preview/phone-memory-queued.png", fullPage: true });
});

test("method disclosures identify custom heuristics and do not claim configured models executed", async ({
  page,
}) => {
  await enter(page);
  await page.getByRole("button", { name: "Source", exact: true }).click();
  const disclosure = page.getByRole("complementary", {
    name: "Implementation disclosure",
    exact: true,
  });
  await expect(disclosure).toContainText(
    "Legacy object matching: handcoded Python/OpenCV baseline",
  );
  await disclosure.getByText("Inspect implementations and sources", { exact: true }).click();
  await expect(disclosure).toContainText("Per-run model evidence is in job traces");
  await expect(disclosure).toContainText(
    "No IEVE, VLFM, ViNT or NoMaD implementation is integrated.",
  );
  await expect(disclosure).toContainText("No learned predictive world model");
  await expect(disclosure).toContainText("Actual author YOLOE visual prompting");
  const response = await page.request.get("/api/implementation");
  expect(response.headers()["cache-control"]).toBe("no-store");
  const inventory = await response.json();
  expect(inventory.meaning).toContain("not_per_run_execution_evidence");
  await mkdir("../runs/capability-audit-2026-11-01", { recursive: true });
  await disclosure.screenshot({
    path: "../runs/capability-audit-2026-11-01/desktop-methods.png",
    style: ".topbar, .sidebar {visibility:hidden!important}",
  });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await disclosure.screenshot({
    path: "../runs/capability-audit-2026-11-01/phone-methods.png",
    style: ".topbar, .sidebar {visibility:hidden!important}",
  });
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByRole("button", { name: "Observe", exact: true }).click();
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await page.getByRole("button", { name: "Room memory", exact: true }).click();
  await page.getByText("Operator assertions and appearance baseline", { exact: true }).click();
  await expect(
    page.getByText(
      "Handcoded Python/OpenCV thresholds and contours propose crops; custom similarity ranks taught objects. No research detector or tracker is used. Identity and region require your assertion.",
      { exact: true },
    ),
  ).toBeVisible();
});

test("vision uses explicit reference inputs, queues without a model worker and cancels", async ({
  page,
}) => {
  await enter(page);
  await page.request.post("/api/demo");
  await page.getByRole("button", { name: "Compare objects", exact: true }).click();
  const panel = page.getByRole("region", { name: "Learned visual perception", exact: true });
  await expect(panel).toContainText("Vision worker unavailable");
  await expect(panel.getByRole("button", { name: "Analyze camera window" })).toBeDisabled();
  await panel.getByRole("checkbox").first().check();
  await panel.getByRole("button", { name: "Analyze camera window" }).click();
  await expect(panel.getByText("Run status: queued · queued", { exact: true })).toBeVisible();
  const queued = await (await page.request.get("/api/vision")).json();
  expect(queued.jobs[0].result).toBeNull();
  expect(queued.jobs[0].request.object_ids).toHaveLength(1);
  await panel.getByRole("button", { name: "Cancel vision job" }).click();
  await expect(panel.getByText("Run status: cancelled · cancelled", { exact: true })).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Compare objects", exact: true }).click();
  await expect(panel.getByText("Run status: cancelled · cancelled", { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  const run = await page.request.get("/api/vision/jobs/" + queued.jobs[0].id);
  expect(run.headers()["cache-control"]).toBe("no-store");
  expect((await run.json()).result).toBeNull();
});

test("tracking fails visibly without the required original-model worker", async ({ page }) => {
  await enter(page);
  await page.getByRole("button", { name: "Track target", exact: true }).click();
  const panel = page.getByRole("region", { name: "Interactive target tracking" });
  await expect(panel.getByText("Tracking worker unavailable", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Select target", exact: true })).toBeDisabled();
  const state = await (await page.request.get("/api/state")).json();
  const response = await page.request.post("/api/tracking/anchors", {
    data: { frame_id: state.camera.frame_id, request_key: "missing-model-test" },
  });
  expect(response.status()).toBe(503);
  expect((await response.json()).error.code).toBe("TRACKING_WORKER_UNAVAILABLE");
  expect((await (await page.request.get("/api/tracking")).json()).sessions).toHaveLength(0);
});

test("station search exposes mandatory worker failure without a simulated success", async ({
  page,
}) => {
  await enter(page);
  await page.getByRole("button", { name: "Missions", exact: true }).click();
  await page.getByRole("button", { name: "Station search", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Find a registered object" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Start station search" })).toBeDisabled();
  await expect(page.getByText("Search worker unavailable — inference cannot start")).toBeVisible();
  await expect(
    page.getByText("No confirmed model sighting. A completed search may remain inconclusive."),
  ).toBeVisible();
  await page.getByText("Method and limitations", { exact: true }).click();
  await expect(
    page.getByText("Kinematic simulator; supplied map and reference images.", { exact: false }),
  ).toBeVisible();
  await page.getByText("Method and limitations", { exact: true }).click();
  await page.setViewportSize({ width: 844, height: 390 });
  const target = await page.getByRole("combobox", { name: "Search target" }).boundingBox();
  await expect(page.getByRole("button", { name: "Memory", exact: true })).toBeVisible();
  const camera = await page.locator(".task-search .workspace-camera .camera-image").boundingBox();
  expect(target && target.y + target.height).toBeLessThanOrEqual(390);
  expect(camera && camera.y + camera.height).toBeLessThanOrEqual(390);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: "../runs/mobile-preview/landscape-search-viewport.png" });
  await page.screenshot({
    path: "../runs/mobile-preview/landscape-search-unavailable.png",
    fullPage: true,
  });

  // Explicit browser-only failure fixture; never model or qualification evidence.
  const failed = {
    id: "unit-long-error",
    object_id: "unit-target",
    status: "failed",
    created_at: "2026-11-02T00:00:00Z",
    revision: "unit-failure",
    views: [],
    result: null,
    method: "Explicit UI test fixture; no model execution claim",
    error: {
      code: "NATIVE_ERROR_TEST",
      message: "OpenCV /io/opencv/modules/geometry/src/usac/estimator.cpp:418: !model.empty()",
    },
  };
  await page.route("**/api/search", (route) =>
    route.fulfill({
      json: {
        enabled: true,
        worker: { alive: false },
        quality_gate: "UNIT_TEST_ONLY",
        runs: [failed],
        sightings: [],
        method: failed.method,
      },
    }),
  );
  await page.route("**/api/search/unit-long-error", (route) => route.fulfill({ json: failed }));
  await expect(page.getByRole("alert")).toContainText("estimator.cpp:418");
  await page.setViewportSize({ width: 844, height: 390 });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("proportional joystick coalesces movement, respects cap and cancels", async ({ page }) => {
  await page.setViewportSize({ width: 900, height: 420 });
  await enter(page);
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  await page.getByRole("button", { name: "Joystick", exact: true }).click();
  await page.getByLabel("Speed cap", { exact: true }).fill("0.2");
  await page.getByRole("button", { name: "Arm controls", exact: true }).click();
  await expect(page.getByRole("button", { name: "Disarm and stop", exact: true })).toBeVisible();
  const stick = page.getByRole("group", { name: "Proportional joystick" }),
    box = (await stick.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height * 0.15);
  await page.mouse.down();
  await expect
    .poll(async () => (await (await page.request.get("/api/state")).json()).control.command.vx_cm_s)
    .toBeGreaterThan(0);
  const s = await (await page.request.get("/api/state")).json();
  expect(s.control.command.vx_cm_s).toBeLessThanOrEqual(s.control.max_forward_cm_s * 0.2);
  await stick.dispatchEvent("pointercancel", { pointerId: 1 });
  await page.mouse.up();
  await expect
    .poll(async () => (await (await page.request.get("/api/state")).json()).control.command.vx_cm_s)
    .toBe(0);
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await expect
    .poll(async () => (await (await page.request.get("/api/state")).json()).control.armed)
    .toBe(false);
});

test("capture persists into Memory and read-only Replay, session records commands", async ({
  page,
}) => {
  await enter(page);
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  const response = page.waitForResponse(
    (r) => r.url().endsWith("/api/captures") && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Camera tools", exact: true }).click();
  await page
    .getByRole("dialog", { name: "Camera tools", exact: true })
    .getByRole("button", { name: "Capture", exact: true })
    .click();
  const capture = await (await response).json();
  await expect(page.getByRole("dialog", { name: "Camera tools", exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "Camera tools", exact: true }).click();
  await page.getByRole("button", { name: "Use capture in memory", exact: true }).click();
  await expect(page.getByAltText("Selected recorded capture")).toHaveAttribute(
    "data-source-url",
    `/api/recordings/${capture.id}/frames/0`,
  );
  await expect(page.getByRole("button", { name: "Add saved capture to episode" })).toBeVisible();
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  await page.getByRole("button", { name: "Camera tools", exact: true }).click();
  await page.getByRole("button", { name: "Record session", exact: true }).click();
  await expect(page.getByRole("button", { name: "Finish recording", exact: true })).toBeVisible();
  const id = (await (await page.request.get("/api/recordings")).json()).active_id;
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByRole("button", { name: "Arm controls", exact: true }).click();
  const forward = page.getByRole("button", { name: "Forward", exact: true });
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  await expect
    .poll(async () => (await (await page.request.get("/api/state")).json()).control.command.vx_cm_s)
    .toBeGreaterThan(0);
  await page.mouse.up();
  await page.getByRole("button", { name: "Camera tools", exact: true }).click();
  await page.getByRole("button", { name: "Finish recording", exact: true }).click();
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await expect
    .poll(async () => (await (await page.request.get(`/api/recordings/${id}`)).json()).status)
    .toBe("completed");
  await page.getByRole("button", { name: "Replay", exact: true }).click();
  await expect(page.getByAltText("Recorded source frame")).toBeVisible();
  await expect
    .poll(async () => (await (await page.request.get("/api/state")).json()).control.armed)
    .toBe(false);
  const recorded = await (await page.request.get(`/api/recordings/${id}`)).json();
  expect(
    recorded.samples
      .flatMap((s: any) => s.accepted_events || [])
      .some((e: any) => e.kind === "command_accepted"),
  ).toBe(true);
  await page.reload();
  await page.getByRole("button", { name: "Replay", exact: true }).click();
  await expect(page.getByAltText("Recorded source frame")).toBeVisible();
  await page.screenshot({
    path: "../runs/mission-console-2026-11-03/synthetic-replay.png",
    fullPage: true,
  });
});

test("phone observer streams browser camera with unknown synchronization and stops on leave", async ({
  playwright,
}) => {
  const browser = await playwright.chromium.launch({
    args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
  });
  const context = await browser.newContext({
    baseURL: "http://127.0.0.1:18766",
    permissions: ["camera"],
  });
  try {
    const page = await context.newPage();
    await enter(page);
    await page.getByRole("button", { name: "Phone camera", exact: true }).click();
    await page.getByRole("button", { name: "Share this phone camera", exact: true }).click();
    await expect(page.getByAltText("External phone camera")).toBeVisible();
    const status = await (await page.request.get("/api/observer")).json();
    expect(status.session.sequence).toBeGreaterThanOrEqual(0);
    expect(status.source_age_s).toBeNull();
    expect(status.calibration_revision).toBeNull();
    await expect
      .poll(async () => (await (await page.request.get("/api/state")).json()).control.armed)
      .toBe(false);
    await page.getByRole("button", { name: "Memory", exact: true }).click();
    await expect
      .poll(async () => (await (await page.request.get("/api/observer")).json()).session)
      .toBeNull();
  } finally {
    await context.close();
    await browser.close();
  }
});

test("native export sends actual ZIP bytes and reports native failure without browser fallback", async ({
  page,
}) => {
  await page.addInitScript(() => {
    const state = window as unknown as {
      exported: { name: string; mime: string; data: string } | null;
      ScoutExport: {
        postMessage: (message: string) => void;
        onmessage: ((event: { data: string }) => void) | null;
      };
    };
    state.exported = null;
    state.ScoutExport = {
      onmessage: null,
      postMessage(message) {
        state.exported = JSON.parse(message);
        queueMicrotask(() =>
          state.ScoutExport.onmessage?.({
            data: '{"error":"Native save was rejected for this test."}',
          }),
        );
      },
    };
  });
  let browserDownloads = 0;
  page.on("download", () => browserDownloads++);
  await enter(page);
  const seeded = await page.request.post("/api/demo");
  expect([200, 409]).toContain(seeded.status());
  if (seeded.status() === 409)
    expect((await seeded.json()).detail).toBe("Demo data requires an empty library.");
  await page.reload();
  await page.getByRole("button", { name: "Missions", exact: true }).click();
  await page.getByRole("button", { name: "Checklists", exact: true }).click();
  const download = page.getByLabel("Download report ZIP");
  await expect(download).toBeVisible();
  const dialog = page.waitForEvent("dialog");
  await download.click();
  const error = await dialog;
  expect(error.message()).toBe("Native save was rejected for this test.");
  await error.dismiss();
  const payload = await page.evaluate(
    () =>
      (window as unknown as { exported: { name: string; mime: string; data: string } }).exported,
  );
  expect(payload.name).toMatch(/^puppypi-report-.*\.zip$/);
  expect(payload.mime).toBe("application/zip");
  expect(Buffer.from(payload.data, "base64").subarray(0, 4)).toEqual(Buffer.from([80, 75, 3, 4]));
  expect(browserDownloads).toBe(0);
});

test("stale metadata cannot force selection of a stale camera image", async ({ page }) => {
  const selected: string[] = [];
  const recentAnnouncements: string[] = [];
  let newerImageReceived = false;
  page.on("request", (request) => {
    if (request.url().includes("/api/frame.jpg")) selected.push(request.url());
  });
  page.on("response", (response) => {
    if (!response.url().includes("/api/frame.jpg") || !response.ok()) return;
    const announced = new URL(response.url()).searchParams.get("trigger");
    const returned = response.headers()["x-frame-id"];
    if (!announced || !returned) return;
    const [announcedSource, announcedSequence] = announced.split(":");
    const [returnedSource, returnedSequence] = returned.split(":");
    if (announcedSource === returnedSource && Number(returnedSequence) > Number(announcedSequence))
      newerImageReceived = true;
  });
  // Delay by two distinct frames. Status can repeat one frame several times.
  await page.routeWebSocket("**/api/live", (ws) => {
    const server = ws.connectToServer();
    server.onMessage((message) => {
      const value = JSON.parse(String(message));
      if (value.type === "status" && value.camera.frame_id) {
        const frame = value.camera.frame_id;
        if (recentAnnouncements.at(-1) !== frame) recentAnnouncements.push(frame);
        if (recentAnnouncements.length > 3) recentAnnouncements.shift();
        value.camera.frame_id = recentAnnouncements[0];
      }
      ws.send(JSON.stringify(value));
    });
  });
  await enter(page);
  await expect.poll(() => selected.length).toBeGreaterThan(0);
  expect(selected.every((url) => !new URL(url).searchParams.has("id"))).toBe(true);
  await expect.poll(() => newerImageReceived).toBe(true);
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  await expect(page.getByRole("button", { name: "Arm controls", exact: true })).toBeEnabled();
  await page.getByRole("button", { name: "Camera tools", exact: true }).click();
  await page
    .getByRole("dialog", { name: "Camera tools", exact: true })
    .getByRole("button", { name: "Capture", exact: true })
    .click();
  await expect(page.getByRole("status").filter({ hasText: /^Saved capture$/ })).toHaveCount(1);
});

test("fresh host camera cannot enable controls for a stale displayed image", async ({ page }) => {
  let stale = false;
  await page.route("**/api/frame.jpg?*", async (route) => {
    const response = await route.fetch();
    // Explicit transport fixture: preserve bytes but report an old capture time.
    await route.fulfill({
      response,
      headers: stale
        ? { ...response.headers(), "x-captured-at": new Date(Date.now() - 10000).toISOString() }
        : response.headers(),
    });
  });
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await page.getByAltText("Robot camera view").waitFor();
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  const arm = page.getByRole("button", { name: "Arm controls", exact: true });
  await expect(arm).toBeEnabled();
  const initialArmBounds = await arm.boundingBox();
  const camera = page.getByAltText("Robot camera view");
  stale = true;
  await expect(arm).toBeDisabled();
  await expect(
    page.getByText("Displayed image is too old. Waiting for a fresh frame."),
  ).toBeVisible();
  await expect(camera).toBeVisible();
  expect(await arm.boundingBox()).toEqual(initialArmBounds);
  await page.getByRole("button", { name: "Camera tools", exact: true }).click();
  await expect(
    page
      .getByRole("dialog", { name: "Camera tools", exact: true })
      .getByRole("button", { name: "Capture", exact: true }),
  ).toBeDisabled();
  await page.keyboard.press("Escape");
  stale = false;
  await expect(arm).toBeEnabled();
  expect(await arm.boundingBox()).toEqual(initialArmBounds);
});

test("control replies use fresh status under 400 ms control round trips", async ({ page }) => {
  test.setTimeout(45000);
  const timers = new Set<ReturnType<typeof setTimeout>>();
  const defer = (work: () => void) => {
    const timer = setTimeout(() => {
      timers.delete(timer);
      work();
    }, 200);
    timers.add(timer);
  };
  await page.routeWebSocket("**/api/live", (socket) => {
    const server = socket.connectToServer();
    socket.onMessage((message) => defer(() => server.send(message)));
    server.onMessage((message) => defer(() => socket.send(message)));
  });
  try {
    await enter(page);
    await page.getByRole("button", { name: "Drive", exact: true }).click();
    await page.getByRole("button", { name: "Arm controls", exact: true }).click();
    const forward = page.getByRole("button", { name: "Forward", exact: true });
    await expect(forward).toBeEnabled();
    await forward.hover();
    await page.mouse.down();
    await expect
      .poll(
        async () => (await (await page.request.get("/api/state")).json()).control.command.vx_cm_s,
      )
      .toBeGreaterThan(0);
    await page.waitForTimeout(2200);
    const held = await (await page.request.get("/api/state")).json();
    expect(held.control.armed).toBe(true);
    expect(held.control.command.vx_cm_s).toBeGreaterThan(0);
    await page.mouse.up();
    await expect
      .poll(
        async () => (await (await page.request.get("/api/state")).json()).control.command.vx_cm_s,
      )
      .toBe(0);
    await page.getByRole("button", { name: "STOP", exact: true }).click();
    await expect
      .poll(async () => (await (await page.request.get("/api/state")).json()).control.armed)
      .toBe(false);
  } finally {
    for (const timer of timers) clearTimeout(timer);
  }
});

test("excessive control RTT remains rejected with a persistent actionable error", async ({
  page,
}) => {
  await page.setViewportSize({ width: 667, height: 375 });
  const timers = new Set<ReturnType<typeof setTimeout>>();
  const defer = (work: () => void) => {
    const timer = setTimeout(() => {
      timers.delete(timer);
      work();
    }, 300);
    timers.add(timer);
  };
  await page.routeWebSocket("**/api/live", (socket) => {
    const server = socket.connectToServer();
    socket.onMessage((message) => defer(() => server.send(message)));
    server.onMessage((message) => defer(() => socket.send(message)));
  });
  try {
    await enter(page);
    await page.getByRole("button", { name: "Drive", exact: true }).click();
    await page.getByRole("button", { name: "Arm controls", exact: true }).click();
    await expect(page.locator(".drive-failure")).toContainText(/expired|timed out/i);
    await expect(page.locator(".drive-failure")).toBeInViewport({ ratio: 1 });
    await expect(page.getByRole("button", { name: "STOP", exact: true })).toBeInViewport({
      ratio: 1,
    });
    await expect(page.getByRole("button", { name: "Arm controls", exact: true })).toBeInViewport({
      ratio: 1,
    });
    await expect(page.getByRole("button", { name: "Forward", exact: true })).toBeDisabled();
    await expect
      .poll(async () => (await (await page.request.get("/api/state")).json()).control.armed)
      .toBe(false);
    await page.screenshot({
      path: "../runs/control-repair-2026-11-03/slow-control-error.png",
      fullPage: true,
    });
  } finally {
    for (const timer of timers) clearTimeout(timer);
  }
});
