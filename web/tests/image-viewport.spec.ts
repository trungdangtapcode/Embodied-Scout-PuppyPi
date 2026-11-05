import { test, expect, type Page } from "@playwright/test";

test.use({ hasTouch: true });

async function editor(page: Page, width = 900, height = 420) {
  await page.setViewportSize({ width, height });
  const prompts: any[] = [];
  // Presentation-only source/job fixture. No model, identity or robot evidence.
  const draft: any = {
    id: "viewport-ui-fixture",
    status: "editing",
    revision: 1,
    views: [],
    job: null,
    image: {
      id: "fixed-ui-image",
      canonical_sha: "authored-viewport-source",
      width: 960,
      height: 720,
      captured_at: "2026-11-05T00:00:00Z",
    },
  };
  await page.route("**/api/enrollments**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.includes("/blobs/"))
      return route.fulfill({
        contentType: "image/svg+xml",
        body: '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="720"><rect width="960" height="720" fill="#243a3c"/><path d="M0 360H960M480 0V720" stroke="#eeb660"/><rect x="400" y="280" width="160" height="160" fill="#758d83"/></svg>',
      });
    if (path === "/api/enrollments")
      return route.fulfill({
        json: {
          enabled: true,
          discarded_count: 0,
          worker: { alive: true, status: "UI fixture only" },
          drafts: [{ id: draft.id, status: draft.status }],
        },
      });
    if (path.endsWith("/selection")) {
      const prompt = route.request().postDataJSON();
      prompts.push(prompt);
      draft.revision++;
      draft.job = {
        id: "fixture-job-" + draft.revision,
        image_id: draft.image.id,
        revision: draft.revision,
        status: "failed",
        prompt,
        result: null,
        error: { code: "EXPLICIT_UI_FIXTURE", message: "No model execution in this viewport test" },
      };
    }
    return route.fulfill({ json: draft });
  });
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console", exact: true }).click();
  await page.getByRole("button", { name: "Register object", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Register object from camera" });
  const svg = dialog.locator(".registration-source");
  await expect(svg).toBeVisible();
  await expect(dialog.getByLabel("Image zoom", { exact: true })).toHaveText("1.0×");
  await page.waitForTimeout(100);
  return { dialog, svg, prompts };
}
async function screen(svg: ReturnType<Page["locator"]>, x: number, y: number) {
  return svg.evaluate(
    (node: SVGSVGElement, p) => {
      const v = new DOMPoint(p.x, p.y).matrixTransform(node.getScreenCTM()!);
      return { x: v.x, y: v.y };
    },
    { x, y },
  );
}
for (const width of [667, 900, 390]) {
  test(`zoom/pan retain original prompt coordinates and Fit at ${width}px`, async ({ page }) => {
    const { dialog, svg, prompts } = await editor(
      page,
      width,
      width === 390 ? 844 : width === 667 ? 375 : 420,
    );
    for (let i = 0; i < 4; i++)
      await dialog.getByRole("button", { name: "Zoom in", exact: true }).click();
    await expect(dialog.getByLabel("Image zoom", { exact: true })).toHaveText("3.3×");
    await dialog.getByRole("button", { name: "Move", exact: true }).click();
    const viewport = await dialog
      .getByLabel("Frozen image viewport", { exact: true })
      .boundingBox();
    const cx = viewport!.x + viewport!.width / 2,
      cy = viewport!.y + viewport!.height / 2;
    await page.mouse.move(cx, cy);
    await page.mouse.down();
    await page.mouse.move(cx + 30, cy + 15);
    await page.mouse.up();
    expect(prompts).toHaveLength(0);
    await dialog.getByRole("button", { name: "Box", exact: true }).click();
    const start = await screen(svg, 460, 340),
      end = await screen(svg, 500, 380);
    await page.mouse.move(start.x, start.y);
    await page.mouse.down();
    await page.mouse.move(end.x, end.y);
    await page.mouse.up();
    await expect.poll(() => prompts.length).toBe(1);
    for (let i = 0; i < 4; i++) expect(prompts[0].box[i]).toBeCloseTo([460, 340, 500, 380][i], 0);
    await expect(dialog.getByRole("button", { name: "Use this mask", exact: true })).toBeDisabled();
    await dialog.getByRole("button", { name: "Fit image", exact: true }).click();
    await expect(dialog.getByLabel("Image zoom", { exact: true })).toHaveText("1.0×");
    // The explicit model-error banner can resize the viewport after selection.
    // Fit must contain/center the entire source in its current available area.
    await expect
      .poll(async () =>
        svg.evaluate((node) => {
          const image = node.getBoundingClientRect();
          const view = node.closest(".image-viewport")!.getBoundingClientRect();
          const fit = Math.min(view.width / 960, view.height / 720);
          return Math.max(
            Math.abs(image.width - 960 * fit),
            Math.abs(image.height - 720 * fit),
            Math.abs(image.x + image.width / 2 - view.x - view.width / 2),
            Math.abs(image.y + image.height / 2 - view.y - view.height / 2),
          );
        }),
      )
      .toBeLessThan(1);
    for (const action of ["STOP", "Fit image", "Zoom in", "Move", "Use this mask"])
      await expect(dialog.getByRole("button", { name: action, exact: true })).toBeInViewport({
        ratio: 1,
      });
    expect(await dialog.evaluate((d) => d.scrollHeight <= innerHeight)).toBe(true);
    await page.screenshot({
      path: `../runs/2026-11-05-registration-viewport/editor-fit-${width}.png`,
    });
  });
}

test("real multi-touch pinch never emits a first-finger point, then zoomed tap maps to source pixels", async ({
  page,
  context,
}) => {
  const { dialog, svg, prompts } = await editor(page);
  await dialog.getByRole("button", { name: "Include", exact: true }).click();
  const box = await dialog.getByLabel("Frozen image viewport", { exact: true }).boundingBox();
  const x = box!.x + box!.width / 2,
    y = box!.y + box!.height / 2;
  const cdp = await context.newCDPSession(page);
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchStart",
    touchPoints: [{ x: x - 30, y, id: 1 }],
  });
  expect(prompts).toHaveLength(0);
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchStart",
    touchPoints: [
      { x: x - 30, y, id: 1 },
      { x: x + 30, y, id: 2 },
    ],
  });
  for (let i = 1; i <= 5; i++) {
    await cdp.send("Input.dispatchTouchEvent", {
      type: "touchMove",
      touchPoints: [
        { x: x - 30 - i * 20, y, id: 1 },
        { x: x + 30 + i * 20, y, id: 2 },
      ],
    });
    await page.waitForTimeout(20);
  }
  await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
  await expect
    .poll(async () =>
      Number((await dialog.getByLabel("Image zoom", { exact: true }).innerText()).replace("×", "")),
    )
    .toBeGreaterThan(1.5);
  expect(prompts).toHaveLength(0);
  const p = await screen(svg, 480, 360);
  await page.touchscreen.tap(p.x, p.y);
  await expect.poll(() => prompts.length).toBe(1);
  expect(prompts[0].labels).toEqual([1]);
  expect(prompts[0].points[0][0]).toBeCloseTo(480, 0);
  expect(prompts[0].points[0][1]).toBeCloseTo(360, 0);
  await expect
    .poll(async () =>
      Number((await dialog.getByLabel("Image zoom", { exact: true }).innerText()).replace("×", "")),
    )
    .toBeGreaterThan(1.5);
  await page.screenshot({ path: "../runs/2026-11-05-registration-viewport/editor-pinch.png" });
});

test("cancelled drawing and pointer ownership cannot publish a selection; resize refits", async ({
  page,
}) => {
  const { dialog, svg, prompts } = await editor(page);
  const a = await screen(svg, 480, 360);
  await page.mouse.move(a.x, a.y);
  await page.mouse.down();
  await svg.dispatchEvent("pointerup", { pointerId: 123, clientX: a.x + 10, clientY: a.y + 10 });
  expect(prompts).toHaveLength(0);
  await page.evaluate(() => window.dispatchEvent(new Event("blur")));
  await page.mouse.up();
  expect(prompts).toHaveLength(0);
  for (let i = 0; i < 3; i++)
    await dialog.getByRole("button", { name: "Zoom in", exact: true }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(dialog.getByLabel("Image zoom", { exact: true })).toHaveText("1.0×");
  expect(prompts).toHaveLength(0);
});

test("Move double-tap, zoom limits and containment never change the prompt", async ({ page }) => {
  const { dialog, prompts } = await editor(page);
  await dialog.getByRole("button", { name: "Move", exact: true }).click();
  const view = dialog.getByLabel("Frozen image viewport", { exact: true });
  const box = await view.boundingBox(),
    x = box!.x + box!.width / 2,
    y = box!.y + box!.height / 2;
  await page.touchscreen.tap(x, y);
  await page.touchscreen.tap(x, y);
  await expect(dialog.getByLabel("Image zoom", { exact: true })).toHaveText("3.0×");
  for (let i = 0; i < 12; i++) {
    const button = dialog.getByRole("button", { name: "Zoom in", exact: true });
    const readout = dialog.getByLabel("Image zoom", { exact: true });
    const before = await readout.innerText();
    if (before === "8.0×") break;
    await button.click();
    await expect(readout).not.toHaveText(before);
  }
  await expect(dialog.getByLabel("Image zoom", { exact: true })).toHaveText("8.0×");
  await expect(dialog.getByRole("button", { name: "Zoom in", exact: true })).toBeDisabled();
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + 400, y + 100);
  await page.mouse.up();
  expect(
    await view.evaluate((node) => {
      const bounds = node.querySelector(".image-pan-bounds")!.getBoundingClientRect();
      const image = node.querySelector(".image-pan-content")!.getBoundingClientRect();
      return (
        image.left <= bounds.left + 1 &&
        image.right >= bounds.right - 1 &&
        image.top <= bounds.top + 1 &&
        image.bottom >= bounds.bottom - 1
      );
    }),
  ).toBe(true);
  await dialog.getByRole("button", { name: "Fit image", exact: true }).click();
  await expect(dialog.getByLabel("Image zoom", { exact: true })).toHaveText("1.0×");
  await expect(dialog.getByRole("button", { name: "Zoom out", exact: true })).toBeDisabled();
  expect(prompts).toHaveLength(0);
});

test("source pixel coordinates remain exact on a DPR-3 phone context", async ({ browser }) => {
  const context = await browser.newContext({ deviceScaleFactor: 3, hasTouch: true });
  try {
    const page = await context.newPage();
    const { dialog, svg, prompts } = await editor(page, 667, 375);
    await dialog.getByRole("button", { name: "Zoom in", exact: true }).click();
    await dialog.getByRole("button", { name: "Exclude", exact: true }).click();
    const p = await screen(svg, 480, 360);
    await page.touchscreen.tap(p.x, p.y);
    await expect.poll(() => prompts.length).toBe(1);
    expect(prompts[0].labels).toEqual([0]);
    expect(prompts[0].points[0][0]).toBeCloseTo(480, 0);
    expect(prompts[0].points[0][1]).toBeCloseTo(360, 0);
  } finally {
    await context.close();
  }
});
