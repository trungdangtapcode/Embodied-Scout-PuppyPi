import { expect } from "../../../web/node_modules/@playwright/test/index.mjs";

export function targetBoxFromEnvironment() {
  const coordinates = JSON.parse(process.env.PUPPYPI_HANDOFF_BOX || "null");
  const normalized = process.env.PUPPYPI_HANDOFF_BOX_NORMALIZED === "1";
  if (!Array.isArray(coordinates) || coordinates.length !== 4 ||
      !coordinates.every(value => Number.isFinite(value) && (!normalized || (value >= 0 && value <= 1)))) {
    throw new Error("An operator-inspected target box is required.");
  }
  return { coordinates, normalized };
}

export async function pinTarget(page, base) {
  const response = page.waitForResponse(r =>
    r.url() === base + "/api/tracking/anchors" && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Select target", exact: true }).click();
  const pin = await response;
  expect(pin.status(), await pin.text()).toBe(202);
  const selection = await pin.json();
  expect(selection.anchor.frame_id).toBe(pin.request().postDataJSON().frame_id);
  return selection;
}

export function toSourceBox({ coordinates, normalized }, { width, height }) {
  return normalized ? coordinates.map((value, i) => Math.round(value * (i % 2 ? height : width))) : coordinates;
}

export async function previewTarget(page, base, targetBox, readSession) {
  const button = name => page.getByRole("button", { name, exact: true });
  const selection = await pinTarget(page, base);
  const box = toSourceBox(targetBox, selection.anchor);
  await page.getByText("Keyboard box input", { exact: true }).click();
  for (const [i, label] of ["left", "top", "right", "bottom"].entries()) {
    await page.getByLabel("Target box " + label, { exact: true }).fill(String(box[i]));
  }
  await button("Preview model mask").click();
  await expect(button("Track this object")).toBeEnabled({ timeout: 15000 });
  const ready = await readSession(selection.id);
  expect(ready.status).toBe("preview_ready");
  expect(ready.preview.candidates[ready.preview.selected].mask_sha).toMatch(/^[a-f0-9]{64}$/);
  return { id: ready.id, anchor: ready.anchor, preview: ready.preview, box };
}
