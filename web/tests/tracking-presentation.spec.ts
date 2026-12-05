import { test, expect, type Page } from "@playwright/test";

// Explicit UI fixtures, not model execution or identity-quality evidence.
const frame = (sequence: number, extra: any = {}) => ({
  sequence,
  generation: 1,
  frame_id: `fixture-camera:${sequence}`,
  image_sha: `source-${sequence}`,
  mask_sha: "shared-mask",
  width: 320,
  height: 240,
  capture_unix_ms: Date.now(),
  captured_at: new Date().toISOString(),
  step_s: 0.03,
  display_age_s: 0.2,
  stale: false,
  observation_state: "live",
  xyxy: [80, 60, 160, 150],
  foreground_pixels: 7200,
  ...extra,
});
const svg = (color: string, mask = false, width = 320) =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="240"><rect width="${width}" height="240" fill="${mask ? "black" : color}"/>${mask ? '<rect x="80" y="60" width="80" height="90" fill="white"/>' : ""}</svg>`;
async function fixture(page: Page, initial: any = frame(1), status = "running") {
  let latest = initial;
  const session: any = {
    id: "fixture-target-abcdef",
    revision: 1,
    generation: 1,
    status,
    error_code: null,
    profile_version: 3,
    temporal_contract: {
      initial_gap_s: 4,
      steady_gap_s: 0.6,
      max_result_age_s: 1,
      quality_qualified: false,
    },
    anchor: frame(0),
    dropped_frames: 0,
    preview: null,
    stream: { phase: "live", pending: 0, pending_replacements: 0, skipped_frames: 0 },
    latest,
    observations: [],
  };
  await page.addInitScript(() => {
    (window as any).trackingPaints = [];
    (window as any).presentationResources = { created: 0, released: 0, svgLive: 0, svgPeak: 0 };
    const svgUrls = new Set<string>();
    const create = URL.createObjectURL.bind(URL),
      revoke = URL.revokeObjectURL.bind(URL);
    URL.createObjectURL = (blob) => {
      (window as any).presentationResources.created++;
      const url = create(blob);
      if ((blob as Blob).type === "image/svg+xml") {
        svgUrls.add(url);
        const r = (window as any).presentationResources;
        r.svgLive = svgUrls.size;
        r.svgPeak = Math.max(r.svgPeak, r.svgLive);
      }
      return url;
    };
    URL.revokeObjectURL = (url) => {
      (window as any).presentationResources.released++;
      svgUrls.delete(url);
      (window as any).presentationResources.svgLive = svgUrls.size;
      return revoke(url);
    };
    window.addEventListener("puppypi-tracking-painted", (e: any) =>
      (window as any).trackingPaints.push(e.detail),
    );
  });
  await page.route("**/api/evidence/source-*", (route) =>
    route.fulfill({
      contentType: "image/svg+xml",
      body: svg(route.request().url().endsWith("source-1") ? "#123456" : "#654321"),
    }),
  );
  await page.route("**/api/tracking/**", (route) => {
    if (route.request().url().includes("/masks/"))
      return route.fulfill({ contentType: "image/svg+xml", body: svg("", true) });
    if (route.request().url().endsWith("/stop") && session.status === "running") {
      session.status = "stopped";
      session.generation++;
    }
    session.latest = latest;
    return route.fulfill({ json: session });
  });
  await page.route("**/api/tracking", (route) =>
    route.fulfill({
      json: {
        enabled: true,
        device: "cuda:0",
        profile_version: 3,
        worker: { alive: true },
        sessions: [session],
      },
    }),
  );
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await page.getByRole("button", { name: "Observe", exact: true }).click();
  await page.getByRole("button", { name: "Track target", exact: true }).click();
  const view = page.locator(".tracking-evidence");
  const wait = (seq: number) => expect(view).toHaveAttribute("data-sequence", String(seq));
  const pixel = () =>
    page
      .locator(".tracking-evidence canvas")
      .evaluate((c: HTMLCanvasElement) =>
        Array.from(c.getContext("2d")!.getImageData(c.width / 2, c.height / 2, 1, 1).data),
      );
  return {
    view,
    wait,
    pixel,
    session,
    set(value: any) {
      latest = value;
    },
    clear() {
      latest = null;
    },
    color: svg,
  };
}

test("atomic paired rendering retains pixels during slow updates and coalesces metadata", async ({
  page,
}) => {
  const f = await fixture(page);
  await f.wait(1);
  const original = await f.pixel();
  await page.evaluate(() => {
    (window as any).blankFrames = 0;
    const monitor = () => {
      const c = document.querySelector(".tracking-evidence canvas") as HTMLCanvasElement | null;
      if (!c) return;
      const p = c.getContext("2d")!.getImageData(c.width / 2, c.height / 2, 1, 1).data;
      if (p[3] === 0 || (p[0] === 11 && p[1] === 13 && p[2] === 14)) (window as any).blankFrames++;
      requestAnimationFrame(monitor);
    };
    requestAnimationFrame(monitor);
  });
  let release!: () => void;
  const hold = new Promise<void>((resolve) => (release = resolve)),
    requests: string[] = [];
  await page.route("**/api/evidence/source-*", async (route) => {
    const id = route.request().url().split("/").at(-1)!;
    requests.push(id);
    if (id === "source-2") await hold;
    await route.fulfill({ contentType: "image/svg+xml", body: svg("#654321") });
  });
  f.set(frame(2));
  await expect.poll(() => requests).toContain("source-2");
  f.set(frame(3));
  await expect(f.view).toHaveAttribute("data-pending", "1");
  f.set(frame(4));
  await expect.poll(() => f.view.getAttribute("data-replacements")).not.toBe("0");
  expect(await f.pixel()).toEqual(original);
  await expect(f.view).toHaveAttribute("data-sequence", "1");
  expect(requests).toEqual(["source-2"]);
  release();
  await f.wait(4);
  expect(requests).toEqual(["source-2", "source-4"]);
  expect(
    await page.evaluate(() => (window as any).presentationResources.svgPeak),
  ).toBeLessThanOrEqual(4);
  expect(await page.evaluate(() => (window as any).blankFrames)).toBe(0);
  await expect(f.view).toHaveAttribute("data-frame-id", "fixture-camera:4");
  await expect
    .poll(() => page.evaluate(() => (window as any).trackingPaints.at(-1)?.sequence))
    .toBe(4);
  expect(
    await page.evaluate(() => (window as any).trackingPaints.map((p: any) => p.sequence)),
  ).not.toContain(3);
  const paints = await page.evaluate(() => (window as any).trackingPaints.length);
  await page.getByRole("button", { name: "Mask fill", exact: true }).click();
  await page.setViewportSize({ width: 900, height: 420 });
  await page.waitForTimeout(150);
  expect(await page.evaluate(() => (window as any).trackingPaints.length)).toBe(paints);
});

test("wrong dimensions, binary mask violation and missing assets retain the last complete pair", async ({
  page,
}) => {
  const f = await fixture(page);
  await f.wait(1);
  const original = await f.pixel();
  await page.route("**/api/evidence/source-2", (route) =>
    route.fulfill({ contentType: "image/svg+xml", body: svg("red", false, 160) }),
  );
  f.set(frame(2));
  await expect(page.getByRole("alert").filter({ hasText: "dimensions" })).toBeVisible();
  expect(await f.pixel()).toEqual(original);
  await expect(f.view).toHaveAttribute("data-sequence", "1");
  await page.route("**/api/tracking/masks/invalid-mask", (route) =>
    route.fulfill({ contentType: "image/svg+xml", body: svg("#888888") }),
  );
  f.set(frame(3, { mask_sha: "invalid-mask" }));
  await expect(page.getByRole("alert").filter({ hasText: "binary" })).toBeVisible();
  await page.route("**/api/tracking/masks/missing-mask", (route) => route.fulfill({ status: 404 }));
  f.set(frame(4, { mask_sha: "missing-mask" }));
  await expect(page.getByRole("alert").filter({ hasText: "request failed" })).toBeVisible();
  expect(await f.pixel()).toEqual(original);
  f.set(frame(5));
  await f.wait(5);
  await expect(page.locator(".tracking-evidence-error")).toHaveCount(0);
});

test("Stop cancels an incomplete pair, retains historical evidence and releases owned blobs", async ({
  page,
}) => {
  const f = await fixture(page);
  await f.wait(1);
  let release!: () => void;
  const hold = new Promise<void>((resolve) => (release = resolve));
  await page.route("**/api/tracking/masks/slow-mask", async (route) => {
    await hold;
    await route.fulfill({ contentType: "image/svg+xml", body: svg("", true) }).catch(() => {});
  });
  f.set(frame(2, { mask_sha: "slow-mask" }));
  await expect(f.view).toHaveAttribute("data-loading", "true");
  await page.getByRole("button", { name: "Stop tracking", exact: true }).click();
  release();
  await expect(page.getByText("Historical evidence", { exact: true })).toBeVisible();
  await expect(f.view).toHaveAttribute("data-sequence", "1");
  await page.getByRole("button", { name: "Camera", exact: true }).click();
  await expect(f.view).toHaveCount(0);
  // SVG assets are exclusive to these declared presentation fixtures.
  await expect
    .poll(() => page.evaluate(() => (window as any).presentationResources.released))
    .toBeGreaterThanOrEqual(3);
  expect(
    await page.evaluate(() => (window as any).trackingPaints.some((p: any) => p.sequence === 2)),
  ).toBe(false);
  await expect
    .poll(() => page.evaluate(() => (window as any).presentationResources.svgLive))
    .toBe(0);
});

test("a backend failure keeps published evidence visible and permits read-only reopen", async ({ page }) => {
  const f = await fixture(page);
  await f.wait(1);
  const original = await f.pixel();
  f.session.status = "failed";
  f.session.error_code = "TRACKING_FRAME_GAP";
  f.session.generation++;
  await expect(page.getByText("TRACKING_FRAME_GAP", { exact: true })).toBeVisible();
  await expect(page.getByText("Historical evidence", { exact: true })).toBeVisible();
  expect(await f.pixel()).toEqual(original);
  await page.getByRole("button", { name: "Camera", exact: true }).click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await page.getByRole("button", { name: "Track target", exact: true }).click();
  await expect(page.getByText("Historical evidence", { exact: true })).toBeVisible();
  await f.wait(1);
  expect(await f.pixel()).toEqual(original);
});

for (const size of [
  { width: 900, height: 420 },
  { width: 667, height: 375 },
  { width: 390, height: 844 },
  { width: 1440, height: 900 },
])
  test(`tracking evidence fills a fixed camera and source annotations fit ${size.width}`, async ({
    page,
  }) => {
    await page.setViewportSize(size);
    const f = await fixture(page);
    await f.wait(1);
    const geometry = await page
      .locator(".tracking-evidence canvas")
      .evaluate((c: HTMLCanvasElement) => {
        const r = c.getBoundingClientRect(),
          scale = Math.min(r.width / 320, r.height / 240);
        return {
          area: (320 * 240 * scale * scale) / (innerWidth * innerHeight),
          bottom: r.bottom,
          right: r.right,
          root: document.documentElement.scrollHeight <= innerHeight,
        };
      });
    expect(geometry.root).toBe(true);
    expect(geometry.bottom).toBeLessThanOrEqual(size.height);
    expect(geometry.right).toBeLessThanOrEqual(size.width);
    expect(geometry.area).toBeGreaterThanOrEqual(size.width === 390 ? 0.15 : 0.22);
    await expect(page.getByRole("button", { name: "Stop tracking", exact: true })).toBeInViewport({
      ratio: 1,
    });
    await page.screenshot({
      path: `../runs/2026-11-05-tracking-presentation/fixture-${size.width}.png`,
    });
    // An empty mask must discard all prior extent/foreground rather than retaining the old target.
    await page.route("**/api/tracking/masks/empty-mask", (route) =>
      route.fulfill({ contentType: "image/svg+xml", body: svg("black") }),
    );
    f.set(frame(2, { xyxy: null, foreground_pixels: 0, mask_sha: "empty-mask" }));
    await f.wait(2);
    await expect(
      page.getByText("No foreground mask in this observation", { exact: true }),
    ).toBeVisible();
  });

test("presentation deadline drops late completion and advances only to latest pending pair", async ({
  page,
}) => {
  const f = await fixture(page);
  await f.wait(1);
  let release!: () => void;
  const hold = new Promise<void>((resolve) => (release = resolve));
  await page.route("**/api/tracking/masks/deadline-mask", async (route) => {
    await hold;
    await route.fulfill({ contentType: "image/svg+xml", body: svg("", true) }).catch(() => {});
  });
  f.set(frame(2, { mask_sha: "deadline-mask" }));
  await expect(f.view).toHaveAttribute("data-loading", "true");
  await expect(page.getByRole("alert").filter({ hasText: "timed out" })).toBeVisible({
    timeout: 6500,
  });
  await expect(f.view).toHaveAttribute("data-sequence", "1");
  f.set(frame(3));
  await f.wait(3);
  release();
  await page.waitForTimeout(150);
  expect(
    await page.evaluate(() => (window as any).trackingPaints.some((p: any) => p.sequence === 2)),
  ).toBe(false);
});

test("source identity collision is visible, delayed history loads once, and generation switch cancels old work", async ({
  page,
}) => {
  const f = await fixture(page, frame(1), "stopped");
  await f.wait(1);
  await expect(page.getByText("Historical evidence", { exact: true })).toBeVisible();
  f.session.status = "running";
  f.set(frame(2));
  await f.wait(2);
  f.set(frame(2, { image_sha: "source-collision" }));
  await expect(page.getByRole("alert").filter({ hasText: "conflicting" })).toBeVisible();
  let release!: () => void;
  const hold = new Promise<void>((resolve) => (release = resolve));
  await page.route("**/api/tracking/masks/old-generation", async (route) => {
    await hold;
    await route.fulfill({ contentType: "image/svg+xml", body: svg("", true) }).catch(() => {});
  });
  f.set(frame(3, { mask_sha: "old-generation" }));
  await expect(f.view).toHaveAttribute("data-loading", "true");
  f.session.generation = 2;
  f.set(frame(1, { generation: 2 }));
  await f.wait(1);
  release();
  await page.waitForTimeout(150);
  expect(
    await page.evaluate(() =>
      (window as any).trackingPaints.some((p: any) => p.generation === 1 && p.sequence === 3),
    ),
  ).toBe(false);
});

test("frozen tracking prompt uses source coordinates after zoom and requires current preview pixels", async ({
  page,
}) => {
  const f = await fixture(page, null, "selecting");
  const image = page.getByRole("img", { name: "Frozen target selection image", exact: true });
  await expect(image).toBeVisible();
  await page.getByRole("button", { name: "Zoom in", exact: true }).click();
  await page.getByRole("button", { name: "Draw box", exact: true }).click();
  const positions = await image.evaluate((svg: SVGSVGElement) =>
    [
      [90, 70],
      [150, 140],
    ].map(([x, y]) => {
      const p = new DOMPoint(x, y).matrixTransform(svg.getScreenCTM()!);
      return { x: p.x, y: p.y };
    }),
  );
  await page.mouse.move(positions[0].x, positions[0].y);
  await page.mouse.down();
  await page.mouse.move(positions[1].x, positions[1].y);
  await page.mouse.up();
  const box = image.locator(".tracking-prompt-box");
  await expect(box).toHaveAttribute("x", /90/);
  await expect(page.getByRole("button", { name: "Preview model mask", exact: true })).toBeEnabled();
  await expect(page.getByRole("button", { name: "Track this object", exact: true })).toBeDisabled();
  // A current model preview still cannot authorize an unsubmitted edited prompt.
  f.session.status = "preview_ready";
  f.session.preview = {
    selected: 0,
    elapsed_s: 0.1,
    candidates: [
      { mask_sha: "shared-mask", model_mask_quality_score: 0.8, foreground_pixels: 7200 },
    ],
  };
  await expect(page.getByRole("button", { name: "Mask candidate 1", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Track this object", exact: true })).toBeDisabled();
});

test("disabled tracking retains a Camera exit instead of trapping the workspace", async ({
  page,
}) => {
  const f = await fixture(page);
  await f.wait(1);
  await page.route("**/api/tracking", (route) => route.fulfill({ json: { enabled: false } }));
  await expect(
    page.getByText(
      "Tracking is disabled on this host. Enable the original SAM/Cutie worker; no substitute is used.",
      { exact: true },
    ),
  ).toBeVisible();
  await page.getByRole("button", { name: "Camera", exact: true }).click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
});
