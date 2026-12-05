import { expect, test } from "@playwright/test";

test("Operator clients have no host administration workspace or API", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await expect(page.getByRole("button", { name: "Drive", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Modules", exact: true })).toHaveCount(0);
  expect((await page.request.get("/api/modules")).status()).toBe(404);
});
