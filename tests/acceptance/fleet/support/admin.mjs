import { adminUrl, button, expect } from "./browser.mjs";

export const robotRowStatus = row => row.locator(":scope > header").getByRole("status");

export async function runSimulatorAction(page, row, id, action) {
  const inventoryUrl = adminUrl + "/api/fleet/robots";
  const received = page.waitForResponse(reply =>
    reply.request().method() === "POST" && reply.url() === inventoryUrl + "/" + id + "/" + action);
  const labels = { start: ["Start simulator", "Ready"], stop: ["Stop simulator", "Stopped"] };
  const [label, terminal] = labels[action];
  await button(row, label).click();
  const reply = await received;
  expect(reply.status()).toBe(202);
  const accepted = await reply.json();
  await expect(robotRowStatus(row)).toHaveText(terminal, { timeout: 85000 });
  const inventory = await page.request.get(inventoryUrl, { timeout: 4000 });
  try {
    expect(inventory.ok()).toBe(true);
    const result = (await inventory.json()).robots.find(robot => robot.id === id).operation;
    expect(result).toMatchObject({ id: accepted.id, state: "succeeded" });
    return result;
  } finally {
    await inventory.dispose();
  }
}
