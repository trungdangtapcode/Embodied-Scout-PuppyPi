import { test, expect } from "@playwright/test";

async function enter(page: import("@playwright/test").Page) {
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  await expect(page.getByRole("button", { name: "Arm controls", exact: true })).toBeEnabled();
}

test("held input, matching host/adapter stages and unrelated-pointer release", async ({ page }) => {
  await page.setViewportSize({ width: 667, height: 375 });
  await enter(page);
  await page.getByRole("button", { name: "Arm controls", exact: true }).click();
  const forward = page.getByRole("button", { name: "Forward", exact: true });
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  await expect(page.getByLabel("Control feedback")).toContainText("Forward held");
  await expect(page.getByLabel("Command delivery stages")).toContainText("Accepted");
  await expect(page.getByLabel("Command delivery stages")).toContainText("ACK #");
  await expect(page.getByLabel("Command delivery stages")).toContainText("Unavailable");
  await forward.dispatchEvent("pointerup", { pointerId: 2 });
  expect(
    (await (await page.request.get("/api/state")).json()).control.command.vx_cm_s,
  ).toBeGreaterThan(0);
  await forward.dispatchEvent("pointercancel", { pointerId: 1 });
  await expect
    .poll(async () => (await (await page.request.get("/api/state")).json()).control.command.vx_cm_s)
    .toBe(0);
  await page.mouse.up();
  await page.getByRole("button", { name: "STOP", exact: true }).click();
  await expect(forward).toBeDisabled();
  await expect
    .poll(async () => {
      const d = await (await page.request.get("/api/control-diagnostics")).json();
      return d.client_observations.some((o: any) => o.display_fps > 0);
    })
    .toBe(true);
  const data = await (await page.request.get("/api/control-diagnostics")).json();
  expect(data.traces.some((t: any) => t.first_adapter_ack_ms !== null)).toBe(true);
});

test("slow diagnostics reporting cannot hold a motion lease or block Stop", async ({ page }) => {
  // Explicit transport fault fixture, not a real phone/network measurement.
  await page.route("**/api/control-observations", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 2500));
    await route
      .fulfill({ status: 503, json: { error: { message: "injected diagnostic failure" } } })
      .catch(() => {});
  });
  await enter(page);
  await page.getByRole("button", { name: "Arm controls", exact: true }).click();
  const forward = page.getByRole("button", { name: "Forward", exact: true });
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  await expect
    .poll(async () => (await (await page.request.get("/api/state")).json()).control.command.vx_cm_s)
    .toBeGreaterThan(0);
  await page.waitForTimeout(1200);
  await page.mouse.up();
  await page.getByRole("button", { name: "STOP", exact: true }).click();
  await expect
    .poll(
      async () => (await (await page.request.get("/api/state")).json()).control.stop_acknowledged,
    )
    .toBe(true);
  await expect(forward).toBeDisabled();
});
