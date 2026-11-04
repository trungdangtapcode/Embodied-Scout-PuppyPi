import { test, expect } from "@playwright/test";
async function enter(page) {
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console", exact: true }).click();
  await page.getByAltText("Robot camera view").waitFor();
}

test("registration requires the real worker and never enables a substitute mask", async ({
  page,
}) => {
  await page.setViewportSize({ width: 900, height: 420 });
  await enter(page);
  await page.getByRole("button", { name: "Register object", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Register object from camera" });
  await expect(
    dialog.getByText("SAM selection worker unavailable. No substitute is used."),
  ).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Freeze frame", exact: true })).toBeDisabled();
  await expect(dialog.getByRole("button", { name: "STOP", exact: true })).toBeInViewport({
    ratio: 1,
  });
  await dialog.getByRole("button", { name: "Discard draft", exact: true }).click();
  await expect(dialog).not.toBeVisible();
});

for (const width of [900, 667])
  test(`frozen-source selection binds coordinates and preserves model failure at ${width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: width === 667 ? 375 : 420 });
    // Only worker health is a declared UI fixture. The backend has no model,
    // returns an actual unavailable error and must not publish a fixture mask.
    await page.route("**/api/enrollments", async (route) => {
      if (route.request().method() !== "GET") return route.continue();
      const response = await route.fetch();
      const data = await response.json();
      await route.fulfill({
        response,
        json: { ...data, worker: { alive: true, status: "explicit browser health fixture" } },
      });
    });
    await enter(page);
    await page.getByRole("button", { name: "Register object", exact: true }).click();
    const dialog = page.getByRole("dialog", { name: "Register object from camera" });
    await dialog.getByRole("button", { name: "Freeze frame", exact: true }).click();
    const svg = dialog.locator(".registration-source");
    await expect(svg).toBeVisible();
    await page.waitForFunction(() => {
      const image = document.querySelector(".registration-source image");
      return image?.getAttribute("href")?.includes("/blobs/");
    });
    // Wait for the canonical image before pointer admission.
    await page.waitForTimeout(200);
    const coords = await svg.evaluate((node: SVGSVGElement) => {
      const m = node.getScreenCTM()!;
      return [
        new DOMPoint(20, 20).matrixTransform(m),
        new DOMPoint(100, 80).matrixTransform(m),
      ].map((p) => ({ x: p.x, y: p.y }));
    });
    const request = page.waitForRequest(
      (r) => r.url().endsWith("/selection") && r.method() === "PUT",
    );
    await page.mouse.move(coords[0].x, coords[0].y);
    await page.mouse.down();
    await page.mouse.move(coords[1].x, coords[1].y);
    await page.mouse.up();
    const body = (await request).postDataJSON();
    for (let i = 0; i < 4; i++) expect(body.box[i]).toBeCloseTo([20, 20, 100, 80][i], 0);
    await expect(dialog.getByRole("alert")).toContainText("SAM selection worker is unavailable");
    await expect(dialog.getByRole("button", { name: "Use this mask", exact: true })).toBeDisabled();
    expect(await dialog.evaluate((node) => node.scrollHeight <= innerHeight)).toBe(true);
    await dialog.getByRole("button", { name: "Pause and close registration" }).click();
    await expect(dialog).not.toBeVisible();
    await page.getByRole("button", { name: "Register object", exact: true }).click();
    await expect(dialog.locator(".registration-source")).toBeVisible();
    await dialog.getByRole("button", { name: "Discard draft", exact: true }).click();
  });

for (const viewport of [
  { width: 667, height: 375 },
  { width: 390, height: 844 },
]) {
  test(`review form keeps Save visible and requires explicit grouping at ${viewport.width}px`, async ({
    page,
  }) => {
    await page.setViewportSize(viewport);
    // Presentation-only fixture. Genuine model/DB acceptance is a separate
    // recorded Gazebo run; these responses must never enter the product server.
    const draft: any = {
      id: "ui-layout-fixture",
      status: "editing",
      revision: 3,
      image: {
        id: "fixture-image",
        canonical_sha: "fixture",
        width: 192,
        height: 192,
        captured_at: "2026-11-04T00:00:00Z",
      },
      job: null,
      views: [
        {
          ordinal: 0,
          image_id: "fixture-image",
          crop_sha: "fixture",
          mask_sha: "fixture",
          source: {},
        },
      ],
    };
    await page.route("**/api/enrollments**", async (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path.includes("/blobs/"))
        return route.fulfill({ path: "public/icon-192.png", contentType: "image/png" });
      if (path === "/api/enrollments")
        return route.fulfill({
          json: {
            enabled: true,
            discarded_count: 0,
            worker: { alive: true, status: "explicit UI fixture" },
            drafts: [{ id: draft.id, status: draft.status }],
          },
        });
      if (path.endsWith("/commit")) {
        expect(route.request().postDataJSON().same_object).toBe(true);
        draft.status = "saved";
        return route.fulfill({ status: 201, json: { id: "explicit-ui-fixture-object" } });
      }
      return route.fulfill({ json: draft });
    });
    await enter(page);
    await page.getByRole("button", { name: "Register object", exact: true }).click();
    const dialog = page.getByRole("dialog", { name: "Register object from camera" });
    const save = dialog.getByRole("button", { name: "Save to library", exact: true });
    await expect(save).toBeInViewport({ ratio: 1 });
    await expect(save).toBeDisabled();
    await dialog.getByLabel("Object name", { exact: true }).fill("Explicit layout test");
    await expect(save).toBeDisabled();
    await dialog
      .getByRole("checkbox", { name: "These views show the same intended object.", exact: true })
      .check();
    await expect(save).toBeEnabled();
    await expect(dialog.getByRole("button", { name: "STOP", exact: true })).toBeInViewport({
      ratio: 1,
    });
    expect(await dialog.evaluate((node) => node.scrollHeight <= innerHeight)).toBe(true);
    await save.click();
    await expect(dialog.getByRole("heading", { name: "Registered", exact: true })).toBeVisible();
    await dialog.getByRole("button", { name: "Open library", exact: true }).click();
  });
}

test("identical mask bytes and delayed crop loads retain generation-correct readiness", async ({
  page,
}) => {
  // A decoded SVG resource may be reused without a second HTTP request. Delay
  // its actual load callback explicitly; this is a readiness test, not a latency benchmark.
  await page.addInitScript(() => {
    const original = EventTarget.prototype.addEventListener;
    (window as any).__delayedSvgLoads = 0;
    EventTarget.prototype.addEventListener = function (type, callback, options) {
      if (type === "load" && this instanceof SVGImageElement && typeof callback === "function") {
        return original.call(
          this,
          type,
          function (event) {
            (window as any).__delayedSvgLoads++;
            setTimeout(() => callback.call(this, event), 350);
          },
          options,
        );
      }
      return original.call(this, type, callback, options);
    };
  });

  await page.setViewportSize({ width: 900, height: 420 });
  // Explicit rendering fixture: never used by a real model/registration server.
  const draft = {
    id: "mask-readiness-fixture",
    status: "editing",
    revision: 2,
    image: {
      id: "image-fixture",
      canonical_sha: "fixture-source",
      width: 192,
      height: 192,
      captured_at: "2026-11-04T00:00:00Z",
    },
    views: [],
    job: {
      id: "job-fixture",
      revision: 2,
      image_id: "image-fixture",
      status: "ready",
      prompt: { points: [], labels: [], box: [0, 0, 192, 192] },
      error: null,
      result: {
        candidates: [0, 1, 2].map(() => ({
          mask_sha: "identical-fixture-mask",
          bbox: [0, 0, 192, 192],
          foreground_pixels: 100,
          model_mask_quality_score: 0.7,
        })),
        metrics: { cache_hit: true, total_s: 0 },
      },
    },
  };
  let sourceLoads = 0;
  await page.route("**/api/enrollments**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.includes("/blobs/")) {
      if (path.endsWith("fixture-source") && ++sourceLoads >= 2)
        await new Promise((resolve) => setTimeout(resolve, 350));
      return route.fulfill({
        path: "public/icon-192.png",
        contentType: "image/png",
        headers: { "Cache-Control": "no-store" },
      });
    }
    if (path === "/api/enrollments")
      return route.fulfill({
        json: {
          enabled: true,
          discarded_count: 0,
          worker: { alive: true, status: "explicit UI fixture" },
          drafts: [{ id: draft.id, status: draft.status }],
        },
      });
    return route.fulfill({ json: draft });
  });
  await enter(page);
  await page.getByRole("button", { name: "Register object", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Register object from camera" });
  const use = dialog.getByRole("button", { name: "Use this mask", exact: true });
  await expect(use).toBeEnabled();
  await dialog.getByRole("button", { name: "Mask 1", exact: true }).click();
  await expect(use).toBeEnabled();
  await dialog.getByRole("button", { name: "Mask 2", exact: true }).click();
  await expect(use).toBeEnabled();
  await use.click();
  const confirm = dialog.getByRole("button", { name: "Confirm this view", exact: true });
  await expect(confirm).toBeDisabled();
  await expect(confirm).toBeEnabled();
  await dialog.getByRole("button", { name: "Refine selection", exact: true }).click();
  await expect(use).toBeEnabled();
  await use.click();
  await expect(confirm).toBeDisabled();
  await expect(confirm).toBeEnabled();
  expect(await page.evaluate(() => (window as any).__delayedSvgLoads)).toBeGreaterThan(0);
  await dialog.getByRole("button", { name: "Pause and close registration" }).click();
});
