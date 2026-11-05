import { test, expect, type Page } from "@playwright/test";
test.use({ hasTouch: true });
async function editor(page: Page, width = 900, height = 420) {
  await page.setViewportSize({ width, height });
  const requests: { path: string; body: any }[] = [];
  // Explicit presentation fixture. SAM/worker/Library acceptance runs separately.
  const source = {
    id: "fixed-source",
    canonical_sha: "ui-source",
    width: 960,
    height: 720,
    captured_at: "2026-11-05T00:00:00Z",
  };
  const result = () => ({
    candidates: [0.45, 0.76, 0.77].map((score, i) => ({
      mask_sha: `ui-mask-${i}`,
      model_mask_quality_score: score,
      foreground_pixels: 100,
      bbox: [250, 200, 450, 400],
    })),
    metrics: { total_s: 0.01 },
    provenance: { method: "original_sam21_tiny_image_predictor" },
  });
  const draft: any = {
    id: "mask-editor-ui-only",
    revision: 2,
    status: "editing",
    image: source,
    views: [],
    job: {
      id: "initial",
      revision: 2,
      image_id: source.id,
      status: "ready",
      prompt: { points: [], labels: [], box: [200, 150, 500, 450] },
      request: { version: 2, kind: "sam", mode: "alternatives" },
      result: result(),
    },
  };
  await page.route("**/api/enrollments**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.includes("/blobs/"))
      return route.fulfill({
        contentType: "image/svg+xml",
        body: `<svg xmlns="http://www.w3.org/2000/svg" width="960" height="720"><rect width="960" height="720" fill="${path.endsWith("ui-source") ? "#263b3e" : "white"}"/><rect x="250" y="200" width="200" height="200" fill="#b64d24"/></svg>`,
      });
    if (path === "/api/enrollments")
      return route.fulfill({
        json: {
          enabled: true,
          worker: { alive: true },
          discarded_count: 0,
          drafts: [{ id: draft.id, status: "editing" }],
        },
      });
    if (path.endsWith("/selection") || path.endsWith("/edits")) {
      const body = route.request().postDataJSON();
      requests.push({ path, body });
      draft.revision++;
      const edited = path.endsWith("/edits");
      const nextResult = edited
        ? {
            ...result(),
            candidates: [
              {
                ...result().candidates[0],
                model_mask_quality_score: null,
                mask_sha: "manual-ui-mask",
              },
            ],
            provenance: { method: "operator_mask_edit" },
          }
        : result();
      draft.job = {
        id: `job-${draft.revision}`,
        revision: draft.revision,
        image_id: source.id,
        status: "ready",
        prompt: edited
          ? draft.job.prompt
          : { points: body.points, labels: body.labels, box: body.box },
        request: {
          version: 2,
          kind: edited ? "operator_edit" : "sam",
          mode: body.method,
          parent: body.parent,
        },
        result: nextResult,
      };
    }
    return route.fulfill({ json: draft });
  });
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console", exact: true }).click();
  await page.getByRole("button", { name: "Register object", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Register object from camera" });
  await expect(dialog.getByRole("button", { name: "Use this mask", exact: true })).toBeEnabled();
  const svg = dialog.locator(".registration-source");
  const screen = async (x: number, y: number) =>
    svg.evaluate(
      (node: SVGSVGElement, p) => {
        const a = new DOMPoint(p.x, p.y).matrixTransform(node.getScreenCTM()!);
        return { x: a.x, y: a.y };
      },
      { x, y },
    );
  return { dialog, svg, requests, screen };
}
for (const [width, height] of [
  [667, 375],
  [900, 420],
  [390, 844],
])
  test(`mask recommendation, source-accurate lasso and approval fit ${width}`, async ({ page }) => {
    const { dialog, svg, requests, screen } = await editor(page, width, height);
    await expect(dialog.getByRole("button", { name: "Mask 3", exact: true })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await dialog.getByRole("button", { name: "Edit mask", exact: true }).click();
    await expect(dialog.getByRole("button", { name: "Use this mask", exact: true })).toBeInViewport(
      { ratio: 1 },
    );
    await dialog.getByRole("button", { name: "Zoom in", exact: true }).click();
    const vertices = [
      [300, 250],
      [400, 250],
      [400, 350],
      [300, 350],
    ];
    const points = await Promise.all(vertices.map((p) => screen(p[0], p[1])));
    await page.mouse.move(points[0].x, points[0].y);
    await page.mouse.down();
    for (const p of points.slice(1)) await page.mouse.move(p.x, p.y);
    await page.mouse.up();
    await expect(svg.locator(".mask-lasso-preview")).toBeVisible();
    await expect(dialog.getByRole("button", { name: "Use this mask", exact: true })).toHaveCount(0);
    await dialog.getByRole("button", { name: "Apply edit", exact: true }).click();
    await expect.poll(() => requests.length).toBe(1);
    const op = requests[0].body;
    expect(op.parent).toEqual({ job_id: "initial", candidate: 2 });
    expect(op.operation.tool).toBe("lasso");
    expect(op.operation.mode).toBe("replace");
    for (let i = 0; i < 4; i++) {
      expect(op.operation.points[i][0]).toBeCloseTo(vertices[i][0], 0);
      expect(op.operation.points[i][1]).toBeCloseTo(vertices[i][1], 0);
    }
    await expect(
      dialog.getByText("Operator-edited mask. Original SAM output and edits are retained."),
    ).toBeVisible();
    await expect(dialog.getByRole("button", { name: "Use this mask", exact: true })).toBeEnabled();
    expect(await dialog.evaluate((e) => e.scrollHeight <= innerHeight)).toBe(true);
  });
test("refinement sends the selected parent and alternatives explicitly clear it", async ({
  page,
}) => {
  const { dialog, requests, screen } = await editor(page);
  await dialog.getByRole("button", { name: "Refine this mask", exact: true }).click();
  await dialog.getByRole("button", { name: "Exclude", exact: true }).click();
  const p = await screen(400, 350);
  await page.mouse.click(p.x, p.y);
  await expect.poll(() => requests.length).toBe(1);
  expect(requests[0].body.parent).toEqual({ job_id: "initial", candidate: 2 });
  expect(requests[0].body.method).toBe("refine");
  await dialog.getByRole("button", { name: "Show alternatives", exact: true }).click();
  await expect.poll(() => requests.length).toBe(2);
  expect(requests[1].body.method).toBe("alternatives");
  expect(requests[1].body.parent).toBeNull();
});
test("a second finger cancels drawing without publishing an edit", async ({ page }) => {
  const { dialog, svg, requests, screen } = await editor(page);
  await dialog.getByRole("button", { name: "Edit mask", exact: true }).click();
  const p = await screen(350, 300);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchStart",
    touchPoints: [{ x: p.x, y: p.y, id: 1 }],
  });
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchMove",
    touchPoints: [{ x: p.x + 15, y: p.y, id: 1 }],
  });
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchStart",
    touchPoints: [
      { x: p.x + 15, y: p.y, id: 1 },
      { x: p.x + 35, y: p.y + 30, id: 2 },
    ],
  });
  await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
  await expect(svg.locator(".mask-lasso-preview")).toHaveCount(0);
  await expect(dialog.getByRole("button", { name: "Apply edit", exact: true })).toHaveCount(0);
  expect(requests).toHaveLength(0);
});

test("changing to Wand cannot erase a newly staged seed through a delayed effect; undo sends only its public parent fields", async ({
  page,
}) => {
  const { dialog, requests, screen } = await editor(page);
  await dialog.getByRole("button", { name: "Edit mask", exact: true }).click();
  await dialog.getByRole("button", { name: "Color Wand", exact: true }).click();
  const p = await screen(350, 300);
  await page.mouse.click(p.x, p.y);
  await page.waitForTimeout(250);
  await expect(dialog.getByRole("button", { name: "Apply edit", exact: true })).toBeEnabled();
  await dialog.getByRole("button", { name: "Apply edit", exact: true }).click();
  await expect.poll(() => requests.length).toBe(1);
  expect(requests[0].body.operation.tool).toBe("wand");
  await expect(dialog.getByRole("button", { name: "Use this mask", exact: true })).toBeEnabled();
  const response = page.waitForRequest((r) => r.url().endsWith("/restore"));
  await dialog.getByRole("button", { name: "Undo mask change", exact: true }).click();
  expect((await response).postDataJSON().parent).toEqual({ job_id: "initial", candidate: 2 });
});
