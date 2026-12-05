import { test, expect, type Page } from "@playwright/test";
async function enter(page: Page) {
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
}
for (const viewport of [
  { width: 900, height: 420 },
  { width: 667, height: 375 },
]) {
  test(`production camera and primary actions fit at ${viewport.width}`, async ({ page }) => {
    await page.setViewportSize(viewport);
    await enter(page);
    for (const name of ["Drive", "Observe"]) {
      await page.getByRole("button", { name, exact: true }).click();
      if (name === "Observe")
        await page.getByRole("button", { name: "Camera", exact: true }).click();
      const img = page.getByAltText("Robot camera view");
      await expect(img).toHaveCSS("object-fit", "contain");
      await expect
        .poll(() =>
          img.evaluate((i: HTMLImageElement) => {
            const r = i.getBoundingClientRect(),
              scale = Math.min(r.width / i.naturalWidth, r.height / i.naturalHeight);
            return (i.naturalWidth * i.naturalHeight * scale * scale) / (innerWidth * innerHeight);
          }),
        )
        .toBeGreaterThanOrEqual(viewport.width === 900 ? 0.3 : 0.25);
      for (const action of name === "Drive"
        ? ["Arm controls", "Forward", "Reverse"]
        : ["Register object"]) {
        await expect(page.getByRole("button", { name: action, exact: true })).toBeInViewport({
          ratio: 1,
        });
      }
      expect(await page.evaluate(() => document.documentElement.scrollHeight <= innerHeight)).toBe(
        true,
      );
      await page.screenshot({
        path: `../runs/2026-11-05-console-implementation/final-${name.toLowerCase()}-${viewport.width}.png`,
      });
    }
  });
}
test("native Back protocol closes overlays, restores safe context and never restores authority", async ({
  page,
}) => {
  // Browser bridge fixture; not evidence of Android hardware Back execution.
  await page.addInitScript(() => {
    (window as any).nativeReplies = [];
    (window as any).ScoutNavigation = {
      postMessage(raw: string) {
        const value = JSON.parse(raw);
        (window as any).nativeReplies.push(value);
        if (value.type === "hello")
          queueMicrotask(() =>
            window.dispatchEvent(
              new CustomEvent("scout-native-ready", { detail: { generation: "test-page" } }),
            ),
          );
      },
    };
  });
  await enter(page);
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  await page.getByRole("button", { name: "Arm controls", exact: true }).click();
  await expect(page.getByRole("button", { name: "Forward", exact: true })).toBeEnabled();
  await page.getByRole("button", { name: "Telemetry", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Telemetry Console", exact: true })).toBeVisible();
  const back = (generation: string, id: number) =>
    page.evaluate(
      ({ generation, id }) => {
        window.dispatchEvent(new Event("blur"));
        window.dispatchEvent(new CustomEvent("scout-native-back", { detail: { generation, id } }));
      },
      { generation, id },
    );
  await back("wrong-page", 1);
  await expect(page.getByRole("dialog", { name: "Telemetry Console", exact: true })).toBeVisible();
  await back("test-page", 2);
  await expect(page.getByRole("dialog", { name: "Telemetry Console", exact: true })).toHaveCount(0);
  expect((await (await page.request.get("/api/state")).json()).control.armed).toBe(false);
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await page.getByRole("button", { name: "Room memory", exact: true }).click();
  await page.reload();
  await expect(page.getByRole("button", { name: "Room memory", exact: true })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  expect((await (await page.request.get("/api/state")).json()).control.armed).toBe(false);
  await back("test-page", 3);
  await expect(page.getByRole("button", { name: "Library", exact: true })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  const replies = await page.evaluate(() =>
    (window as any).nativeReplies.filter((v: any) => v.type === "back_result"),
  );
  expect(replies.at(-1)).toMatchObject({ id: 3, action: "handled" });

  await page.getByRole("button", { name: "Console settings", exact: true }).click();
  await page.getByRole("dialog", { name: "Console settings", exact: true })
    .getByRole("button", { name: "Sign out this device", exact: true }).click();
  await expect(page.getByLabel("Pairing code")).toBeVisible();
  await back("test-page", 4);
  const afterSignOut = await page.evaluate(() =>
    (window as any).nativeReplies.filter((v: any) => v.type === "back_result").at(-1),
  );
  expect(afterSignOut).toMatchObject({ id: 4, action: "exit" });
});
test("Live samples advance while archive requests fail and archive recording is unavailable", async ({
  page,
}) => {
  await enter(page);
  await page.route("**/api/telemetry", (route) =>
    route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({ detail: "Injected unavailable archive" }),
    }),
  );
  await page.getByRole("button", { name: "Telemetry", exact: true }).click();
  const status = page.locator(".telemetry-state");
  await expect(status).toContainText("Live");
  await expect(page.getByRole("alert")).toContainText("Archive / collector warning");
  await expect.poll(() => status.getAttribute("data-sample-ns")).not.toBeNull();
  const first = await status.getAttribute("data-sample-ns");
  await expect.poll(() => status.getAttribute("data-sample-ns")).not.toBe(first);
  await page
    .getByRole("dialog", { name: "Telemetry Console", exact: true })
    .getByRole("button", { name: "STOP", exact: true })
    .click();
  expect((await (await page.request.get("/api/state")).json()).control.armed).toBe(false);
});
