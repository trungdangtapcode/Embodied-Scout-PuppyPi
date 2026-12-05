import { test, expect, type Page } from "@playwright/test";

async function enter(page: Page) {
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await page.getByRole("button", { name: "Telemetry", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Telemetry Console", exact: true })).toBeVisible();
  await expect(page.locator(".telemetry-state")).not.toContainText(/\b0 records\b/);
}

test("actual app telemetry pause, original events, MCAP export/import and unmount", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await enter(page);
  const panel = page.getByRole("dialog", { name: "Telemetry Console", exact: true });
  await panel.getByRole("button", { name: "Pause telemetry", exact: true }).click();
  const frozen = await panel.locator(".telemetry-state").textContent();
  await page.waitForTimeout(600);
  expect(await panel.locator(".telemetry-state").textContent()).toBe(frozen);
  await panel.getByRole("button", { name: "Resume telemetry", exact: true }).click();
  const historyOption = panel
    .getByRole("combobox", { name: "Telemetry session" })
    .locator("option")
    .filter({ hasText: "History" })
    .first();
  await panel
    .getByRole("combobox", { name: "Telemetry session" })
    .selectOption((await historyOption.getAttribute("value"))!);
  await panel.getByRole("button", { name: "Events", exact: true }).click();
  await expect(panel.locator(".telemetry-event-list button").first()).toBeVisible();
  await panel.locator(".telemetry-event-list button").first().click();
  await expect(panel.getByAltText("Original telemetry frame")).toBeVisible();
  const originalSource = await panel.getByAltText("Original telemetry frame").getAttribute("src");
  const original = await (await page.request.get(originalSource!)).body();
  expect(original[0]).toBe(255);
  await panel.getByRole("button", { name: "Locate on signals", exact: true }).click();
  await expect(panel.locator(".uplot")).toHaveCount(2);
  await panel.getByRole("combobox", { name: "Signal group" }).selectOption("control");
  for (const plot of await panel.locator(".uplot").all()) {
    await expect(plot.locator(".u-label").last()).toHaveText("ms");
  }
  const historyId = await panel.getByRole("combobox", { name: "Telemetry session" }).inputValue();
  await panel.getByRole("combobox", { name: "Telemetry session" }).selectOption("@live");
  await panel.getByRole("button", { name: "Processes", exact: true }).click();
  await expect(panel.getByText("host_api", { exact: false }).first()).toBeVisible();
  await panel.getByRole("combobox", { name: "Telemetry session" }).selectOption(historyId);
  await panel.getByRole("button", { name: "Sessions", exact: true }).click();
  const downloading = page.waitForEvent("download");
  await panel.getByRole("button", { name: "Export this page · MCAP", exact: true }).click();
  const download = await downloading;
  expect(download.suggestedFilename()).toBe("scout-telemetry.mcap");
  await panel.getByLabel("Import MCAP", { exact: true }).setInputFiles((await download.path())!);
  await expect(
    panel.locator(".telemetry-session").filter({ hasText: "imported" }).first(),
  ).toBeVisible();
  expect((await (await page.request.get("/api/state")).json()).control.armed).toBe(false);
  let requests = 0;
  page.on("request", (r) => {
    if (r.url().includes("/api/telemetry")) requests++;
  });
  await panel.getByRole("button", { name: "Close telemetry", exact: true }).click();
  await expect(panel).toHaveCount(0);
  await page.waitForTimeout(300);
  const afterClose = requests;
  await page.waitForTimeout(750);
  expect(requests).toBe(afterClose);
  expect(errors).toEqual([]);
});

for (const size of [
  { width: 1440, height: 900 },
  { width: 900, height: 420 },
  { width: 667, height: 375 },
  { width: 390, height: 844 },
]) {
  test(`telemetry workspace remains in viewport ${size.width}`, async ({ page }) => {
    await page.setViewportSize(size);
    await enter(page);
    const panel = page.getByRole("dialog", { name: "Telemetry Console", exact: true });
    await expect(panel.getByRole("button", { name: "STOP", exact: true })).toBeInViewport({
      ratio: 1,
    });
    for (const name of ["Signals", "Events", "Processes", "Sessions"]) {
      await expect(panel.getByRole("button", { name, exact: true })).toBeInViewport({ ratio: 1 });
    }
    for (const plot of await panel.locator(".uplot").all())
      await expect(plot).toBeInViewport({ ratio: 1 });
    expect(
      await panel.evaluate(
        (node) => node.scrollHeight <= innerHeight && node.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await page.screenshot({
      path: `../runs/telemetry-console-implementation-2026-11-04/app-signals-${size.width}.png`,
    });
    await panel.getByRole("button", { name: "Processes", exact: true }).click();
    await page.screenshot({
      path: `../runs/telemetry-console-implementation-2026-11-04/app-processes-${size.width}.png`,
    });
  });
}

test("slow diagnostic reads stay single flight and do not block independent Stop", async ({
  page,
}) => {
  await enter(page);
  let active = 0,
    maximum = 0;
  await page.route("**/api/telemetry", async (route) => {
    active++;
    maximum = Math.max(maximum, active);
    await new Promise((resolve) => setTimeout(resolve, 1200));
    try {
      await route.continue();
    } finally {
      active--;
    }
  });
  const panel = page.getByRole("dialog", { name: "Telemetry Console", exact: true });
  await page.waitForTimeout(1500);
  await panel.getByRole("button", { name: "STOP", exact: true }).click();
  await expect
    .poll(async () => (await (await page.request.get("/api/state")).json()).control.reason)
    .toBe("operator_stop");
  expect(maximum).toBeLessThanOrEqual(1);
  await panel.getByRole("button", { name: "Close telemetry", exact: true }).click();
});
