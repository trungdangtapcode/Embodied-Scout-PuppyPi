import { test, expect, type Locator, type Page } from "@playwright/test";
import { openWorkspaceTool } from "../../tests/acceptance/common/workspace-tools.mjs";

const navigationBackend = (url: URL) =>
  url.pathname === "/api/waypoints/backend" && url.search === "?task=vlnce";

async function expectEightPoints(page: Page) {
  const plot = page.getByRole("img", {
    name: "Predicted waypoints; forward is up and left is left", exact: true,
  });
  await expect(plot).toBeVisible();
  await expect(plot.locator("circle.path-point")).toHaveCount(8);
  await expect(plot.locator("line.path-heading")).toHaveCount(8);
  return plot;
}

async function enter(page: Page) {
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await page.getByRole("button", { name: "Missions", exact: true }).click();
  await openWorkspaceTool(page, "Waypoints");
}

async function cameraDimensions(image: Locator) {
  let measured!: { height: number; width: number; containedWidth: number; containedHeight: number };
  await expect.poll(async () => {
    const frame = await image.evaluate((node: HTMLImageElement) => {
      const { naturalWidth, naturalHeight } = node;
      if (!node.complete || !naturalWidth || !naturalHeight) return null;
      const { width, height } = node.getBoundingClientRect();
      const scale = Math.min(width / naturalWidth, height / naturalHeight);
      return { width, height, containedWidth: naturalWidth * scale, containedHeight: naturalHeight * scale };
    });
    if (!frame) return 0;
    measured = frame;
    return frame.containedHeight;
  }).toBeGreaterThan(0);
  return measured;
}

test("recorded startup capacity fault remains visible outside the query scroller", async ({
  page,
}) => {
  await page.setViewportSize({ width: 900, height: 420 });
  await page.route(navigationBackend, (route) =>
    route.fulfill({
      json: {
        ready: false,
        code: "WAYPOINT_TRANSPORT_FAILED",
        message: "Dedicated model worker unavailable.",
        recorded_startup_attempt: {
          utc: "2026-11-11T00:00:00Z",
          code: "WAYPOINT_GPU_CAPACITY",
          message: "Explicit startup UI fixture; not a live GPU measurement.",
        },
      },
    }),
  );
  await enter(page);
  await expect(page.locator(".waypoint-health-line")).toContainText(
    "Last startup: WAYPOINT_GPU_CAPACITY",
  );
  await page.getByLabel("Target instruction").fill("Follow the person wearing a red jacket.");
  await expect(page.locator(".waypoint-health-line")).toBeInViewport({ ratio: 1 });
  await page.getByText("Last recorded startup attempt", { exact: true }).click();
  await expect(
    page.getByText("Explicit startup UI fixture; not a live GPU measurement.", { exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Capture & run" })).toBeDisabled();
});

for (const viewport of [
  { width: 1440, height: 900 },
  { width: 900, height: 420 },
  { width: 844, height: 390 },
  { width: 667, height: 375 },
]) {
  test(`waypoint dashboard shows honest missing-worker state and fits ${viewport.width}`, async ({
    page,
  }) => {
    await page.setViewportSize(viewport);
    await enter(page);
    await expect(
      page.getByText("Capture one frame for MiniCPM. DAM disabled.", { exact: true }),
    ).toBeVisible();
    await expect(page.getByText("Model worker required", { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Capture & run" })).toBeDisabled();
    await page.getByLabel("Target instruction").fill("Follow the person wearing a red jacket.");
    expect(
      await page
        .getByLabel("Target instruction")
        .evaluate((node) => getComputedStyle(node).resize === "none"),
    ).toBe(true);
    expect(
      await page
        .locator(".native-console")
        .evaluate((node) => getComputedStyle(node).userSelect === "none"),
    ).toBe(true);
    expect(
      await page
        .locator(".waypoint-pane-scroll")
        .evaluate(
          (panel) =>
            panel.scrollHeight <= panel.clientHeight && panel.scrollWidth <= panel.clientWidth,
        ),
    ).toBe(true);
    await expect(page.getByRole("button", { name: "Capture & run" })).toBeInViewport({
      ratio: 1,
    });
    await expect(page.getByRole("button", { name: "STOP", exact: true })).toBeInViewport({
      ratio: 1,
    });
    await expect(page.getByAltText("Robot camera view")).toBeInViewport({ ratio: 1 });
    expect(await page.evaluate(() => document.documentElement.scrollHeight <= innerHeight)).toBe(
      true,
    );
    const img = page.getByAltText("Robot camera view");
    const regular = await cameraDimensions(img);
    expect(regular.width).toBeGreaterThan(200);
    expect(regular.height).toBeGreaterThan(110);
    if (viewport.width === 900) {
      expect(regular.containedWidth).toBeGreaterThanOrEqual(460);
      expect(regular.containedHeight).toBeGreaterThanOrEqual(345);
    } else if (viewport.width === 667) {
      expect(regular.containedWidth).toBeGreaterThanOrEqual(350);
      expect(regular.containedHeight).toBeGreaterThanOrEqual(260);
    }
    const shutterRegular = await page.getByRole("button", { name: "Capture & run" }).boundingBox();
    expect(shutterRegular!.height).toBeGreaterThanOrEqual(44);
    if (viewport.width > viewport.height) {
      expect(shutterRegular!.x).toBeGreaterThan(viewport.width * 0.55);
    }
    const expand = page.getByRole("button", { name: "Expand camera", exact: true });
    await expand.click();
    await expect(page.getByRole("button", { name: "Exit expanded camera" })).toBeInViewport();
    await expect(page.getByRole("button", { name: "STOP", exact: true })).toBeInViewport();
    const expanded = await cameraDimensions(img);
    expect(expanded.height).toBeGreaterThan(regular.height);
    expect(expanded.containedHeight).toBeGreaterThan(regular.containedHeight);
    if (viewport.width === 900) {
      expect(expanded.containedWidth).toBeGreaterThanOrEqual(480);
      expect(expanded.containedHeight).toBeGreaterThanOrEqual(360);
    } else if (viewport.width === 667) {
      expect(expanded.containedWidth).toBeGreaterThanOrEqual(420);
      expect(expanded.containedHeight).toBeGreaterThanOrEqual(315);
    }
    const shutterExpanded = await page.getByRole("button", { name: "Capture & run" }).boundingBox();
    expect(shutterExpanded!.height).toBeGreaterThanOrEqual(44);
    if (viewport.width > viewport.height) {
      expect(shutterExpanded!.x).toBeGreaterThan(viewport.width * 0.65);
    }
    await page.keyboard.press("Escape");
    await expect(expand).toBeVisible();
    await page.getByRole("button", { name: "Path", exact: true }).click();
    await expect(page.getByText("No model path yet", { exact: true })).toBeVisible();
    await expect(page.locator(".waypoint-trajectory")).toHaveCount(0);
    await page.getByRole("button", { name: "Drive", exact: true }).last().click();
    await expect(page.getByRole("button", { name: "Arm controls", exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Forward", exact: true })).toBeDisabled();
  });
}

test("explicit UI fixture pairs original input with path, not a learned-inference claim", async ({
  page,
}) => {
  await page.setViewportSize({ width: 900, height: 420 });
  let job: any = null;
  let input = Buffer.alloc(0);
  let accepted: any = null;
  await page.route(navigationBackend, (route) =>
    route.fulfill({ json: { ready: true, device: "UI fixture · no model inference" } }),
  );
  await page.route(/\/api\/waypoints$/, async (route) => {
    if (route.request().method() === "POST") {
      accepted = route.request().postDataJSON();
      const points = Array.from({ length: 8 }, (_, i) => [i * 0.15, i * i * 0.015, i * 0.05]);
      job = {
        id: "ui-fixture-no-inference",
        instruction: accepted.instruction,
        frame_id: accepted.frame_id,
        captured_at: "2026-11-11T00:00:00Z",
        source_mode: "UI fixture · no model inference",
        source_age_s: 1.5,
        status: "completed",
        error: null,
        result: { waypoints: points, base_velocity: [0.2, 0, 0.1], e2e_ms: 250 },
        roundtrip_ms: 270,
      };
      await route.fulfill({ status: 202, json: job });
    } else await route.fulfill({ json: { enabled: true, busy: false, fault: null, latest: job } });
  });
  let imageRequests = 0;
  await page.route("**/api/waypoints/ui-fixture-no-inference/image", (route) => {
    imageRequests++;
    return route.fulfill({ contentType: "image/jpeg", body: input });
  });
  await enter(page);
  input = await (await page.request.get("/api/frame.jpg")).body();
  await page.getByLabel("Target instruction").fill("Follow the person wearing a red jacket.");
  await page.getByRole("button", { name: "Capture & run" }).click();
  await expect(page.getByText("8 waypoints ready")).toBeVisible();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await expect(page.getByAltText("Exact waypoint inference input")).toHaveCount(0);
  expect(accepted.instruction).toBe("Follow the person wearing a red jacket.");
  expect(accepted.task).toBe("vlnce");
  expect(Object.keys(accepted).sort()).toEqual(["frame_id", "instruction", "request_key", "task"]);
  await page.getByRole("button", { name: "Path", exact: true }).click();
  const plot = await expectEightPoints(page);
  await expect(plot).toBeInViewport({ ratio: 1 });
  const disclosure = await page
    .getByText("Waypoint coordinates", { exact: true })
    .locator("..")
    .boundingBox();
  expect(disclosure!.height).toBeLessThanOrEqual(52);
  expect(
    await page
      .locator(".waypoint-pane-scroll")
      .evaluate((panel) => panel.scrollWidth <= panel.clientWidth),
  ).toBe(true);
  expect(imageRequests).toBe(0);
  await page.getByRole("button", { name: "Probe input", exact: true }).click();
  await expect(
    page.getByRole("figure").getByText("UI fixture · no model inference", { exact: true }),
  ).toBeVisible();
  await expect(page.getByAltText("Exact waypoint inference input")).toBeVisible();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  const inputAge = async () => {
    const text = await page.getByRole("figure").locator("figcaption").innerText();
    return Number(text.match(/Input age upper bound:\s*([\d.]+)/)![1]);
  };
  const before = await inputAge();
  await page.route(/\/api\/waypoints$/, (route) => route.abort("internetdisconnected"));
  await page.waitForTimeout(1800);
  expect(await inputAge()).toBeGreaterThan(before + 1.2);
  await page.getByRole("button", { name: "Query", exact: true }).click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await expect(page.locator(".waypoint-trajectory")).toHaveCount(0);
});

test("cancel rejects stale overview and delayed pixels after returning to live", async ({
  page,
}) => {
  let job: any = null;
  let input = Buffer.alloc(0);
  let staleSeen!: () => void, releaseStale!: () => void;
  const stalePending = new Promise<void>((resolve) => {
    staleSeen = resolve;
  });
  const release = new Promise<void>((resolve) => {
    releaseStale = resolve;
  });
  let capturedStale = false;
  await page.route(navigationBackend, (route) =>
    route.fulfill({ json: { ready: true, device: "UI fixture · no model inference" } }),
  );
  await page.route(/\/api\/waypoints$/, async (route) => {
    if (route.request().method() === "POST") {
      const payload = route.request().postDataJSON();
      job = {
        id: "cancel-fixture",
        instruction: payload.instruction,
        frame_id: payload.frame_id,
        captured_at: "2026-11-11T00:00:00Z",
        source_mode: "UI fixture · no model inference",
        source_age_s: 0.1,
        status: "running",
        result: null,
        error: null,
        roundtrip_ms: null,
      };
      await route.fulfill({ status: 202, json: job });
    } else {
      const snapshot = structuredClone(job);
      if (job?.status === "running" && !capturedStale) {
        capturedStale = true;
        staleSeen();
        await release;
      }
      await route.fulfill({
        json: { enabled: true, busy: job?.status === "running", fault: null, latest: snapshot },
      });
    }
  });
  await page.route("**/api/waypoints/cancel-fixture/image", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 3000));
    await route.fulfill({ contentType: "image/jpeg", body: input }).catch(() => {});
  });
  await page.route("**/api/waypoints/cancel-fixture/cancel", (route) => {
    job = {
      ...job,
      status: "cancelled",
      error: { code: "WAYPOINT_CANCELLED", message: "Explicit UI cancellation fixture" },
    };
    return route.fulfill({ json: job });
  });
  await enter(page);
  input = await (await page.request.get("/api/frame.jpg")).body();
  await page.getByLabel("Target instruction").fill("Follow the person wearing a red jacket.");
  await page.getByRole("button", { name: "Capture & run" }).click();
  await stalePending;
  await expect(page.getByText("Running inference…", { exact: true })).toBeVisible();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await page.getByRole("button", { name: "Probe input", exact: true }).click();
  await page.getByRole("button", { name: "Cancel publication", exact: true }).click();
  await expect(page.getByText("Capture cancelled", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Query", exact: true }).click();
  releaseStale();
  await page.waitForTimeout(2000);
  await expect(page.getByText("Capture cancelled", { exact: true })).toBeVisible();
  await expect(page.getByAltText("Exact waypoint inference input")).toHaveCount(0);
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await expect(page.locator(".waypoint-trajectory")).toHaveCount(0);
});

test("job-bound result notification opens matching path and clears on new capture, cancel, or failure", async ({
  page,
}) => {
  await page.setViewportSize({ width: 900, height: 420 });
  let job: any = null;
  let count = 0;
  const points = Array.from({ length: 8 }, (_, i) => [i * 0.12, i * 0.02, 0]);
  await page.route(navigationBackend, (route) =>
    route.fulfill({ json: { ready: true, device: "UI fixture · no model inference" } }),
  );
  await page.route(/\/api\/waypoints$/, async (route) => {
    if (route.request().method() === "POST") {
      const payload = route.request().postDataJSON();
      count++;
      if (count === 1 || count === 3) {
        job = {
          id: `job-notice-${count}`,
          instruction: payload.instruction,
          frame_id: payload.frame_id,
          captured_at: "2026-11-11T00:00:00Z",
          source_mode: "UI fixture · no model inference",
          source_age_s: 0.4,
          status: "completed",
          error: null,
          result: { waypoints: points, base_velocity: [0.15, 0, 0], e2e_ms: 180 },
          roundtrip_ms: 195,
        };
      } else if (count === 2) {
        job = {
          id: "job-notice-2",
          instruction: payload.instruction,
          frame_id: payload.frame_id,
          captured_at: "2026-11-11T00:00:01Z",
          source_mode: "UI fixture · no model inference",
          source_age_s: 0.2,
          status: "running",
          error: null,
          result: null,
          roundtrip_ms: null,
        };
      } else {
        job = {
          id: "job-notice-4",
          instruction: payload.instruction,
          frame_id: payload.frame_id,
          captured_at: "2026-11-11T00:00:03Z",
          source_mode: "UI fixture · no model inference",
          source_age_s: 0.2,
          status: "failed",
          error: { code: "WAYPOINT_TIMEOUT", message: "Explicit UI timeout fixture." },
          result: null,
          roundtrip_ms: null,
        };
      }
      await route.fulfill({ status: 202, json: job });
    } else {
      await route.fulfill({
        json: { enabled: true, busy: job?.status === "running", fault: null, latest: job },
      });
    }
  });
  await page.route("**/api/waypoints/job-notice-2/cancel", (route) => {
    job = {
      ...job,
      status: "cancelled",
      error: { code: "WAYPOINT_CANCELLED", message: "Explicit UI cancellation fixture" },
    };
    return route.fulfill({ json: job });
  });
  await enter(page);
  await page.getByLabel("Target instruction").fill("Follow the orange cube.");
  await page.getByRole("button", { name: "Expand camera", exact: true }).click();
  await page.getByRole("button", { name: "Capture & run" }).click();
  const notice = page.locator(".waypoint-result-notice");
  await expect(notice).toBeVisible();
  await expect(notice).toHaveAttribute("data-job-id", "job-notice-1");
  await page.getByRole("button", { name: "Capture & run" }).click();
  await expect(notice).toHaveCount(0);
  await page.getByRole("button", { name: "Cancel publication", exact: true }).click();
  await expect(notice).toHaveCount(0);
  await page.getByRole("button", { name: "Capture & run" }).click();
  await expect(notice).toBeVisible();
  await expect(notice).toHaveAttribute("data-job-id", "job-notice-3");
  await notice.click();
  await expect(page.getByRole("button", { name: "Expand camera", exact: true })).toBeVisible();
  await expectEightPoints(page);
  await expect(notice).toHaveCount(0);
  await page.getByRole("button", { name: "Capture & run" }).click();
  await expect(page.getByText("Capture failed", { exact: true })).toBeVisible();
  await expect(page.getByRole("alert")).toContainText("Explicit UI timeout fixture.");
  await expect(notice).toHaveCount(0);
});
