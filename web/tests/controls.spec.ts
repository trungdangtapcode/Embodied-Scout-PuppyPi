import { test, expect } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { openWorkspaceTool } from "../../tests/acceptance/common/workspace-tools.mjs";

// Real UI on the disposable synthetic server; no AI or hardware evidence.
for (const viewport of [
  { width: 1440, height: 1000 },
  { width: 900, height: 420 },
  { width: 390, height: 844 },
]) {
  test(`shared controls preserve keyboard and form behavior at ${viewport.width}px`, async ({
    page,
  }) => {
    const phase = process.env.PUPPYPI_CONTROL_AUDIT_PHASE || "after";
    const directory = `../runs/control-audit-2026-11-03/${phase}`;
    await mkdir(directory, { recursive: true });
    await page.setViewportSize(viewport);
    await page.goto("/");
    await page.getByLabel("Pairing code").fill("synthetic-browser-test");
    await page.getByRole("button", { name: "Open Field Console", exact: true }).click();
    await expect(
      page.getByRole("heading", { name: "Observe", level: 1, exact: true }),
    ).toBeVisible();
    await page.getByText("Evidence notebook and activity", { exact: true }).click();
    if (!(await (await page.request.get("/api/objects")).json()).length) {
      await page.getByRole("button", { name: "Load demo data", exact: true }).click();
    }
    await expect(page.locator(".memory-count strong")).not.toHaveText("0");
    await page.getByRole("button", { name: "Drive", exact: true }).click();
    const slider = page.getByRole("slider", { name: "Speed cap" });
    const initial = await slider.inputValue();
    if (phase === "after") {
      expect((await slider.boundingBox())!.height).toBeGreaterThanOrEqual(44);
      if (viewport.width === 900) {
        await expect(slider).toBeInViewport({ ratio: 1 });
        await expect(
          page.getByRole("button", { name: "Arm controls", exact: true }),
        ).toBeInViewport({ ratio: 1 });
      }
    }
    await slider.focus();
    await page.keyboard.press("ArrowLeft");
    expect(Number(await slider.inputValue())).toBeLessThan(Number(initial));
    await expect(page.getByRole("button", { name: "Forward", exact: true })).toBeDisabled();
    await page.screenshot({
      path: `${directory}/drive-${viewport.width}.png`,
      fullPage: false,
      animations: "disabled",
    });

    await page.getByRole("button", { name: "Source", exact: true }).click();
    const disclosure = page.locator("summary", { hasText: "Inspect implementations and sources" });
    await disclosure.focus();
    await page.keyboard.press("Enter");
    await expect(disclosure.locator("..")).toHaveAttribute("open", "");
    await page.screenshot({
      path: `${directory}/disclosure-${viewport.width}.png`,
      fullPage: false,
      animations: "disabled",
    });
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);

    await page.getByRole("button", { name: "Missions", exact: true }).click();
    await openWorkspaceTool(page, "Checklists");
    const checklist = page.getByRole("combobox", { name: "Checklist", exact: true });
    await checklist.selectOption({ index: 1 });
    await page.screenshot({
      path: `${directory}/items-${viewport.width}.png`,
      fullPage: false,
      animations: "disabled",
    });
    await page.getByRole("button", { name: "Create new", exact: true }).click();
    const checkbox = page.getByRole("checkbox").first();
    if (phase === "after") {
      const box = (await checkbox.boundingBox())!;
      expect(box.width).toBeGreaterThanOrEqual(44);
      expect(box.height).toBeGreaterThanOrEqual(44);
    }
    await checkbox.focus();
    await page.keyboard.press("Space");
    await expect(checkbox).toBeChecked();
    const formValues = await checkbox.evaluate((input: HTMLInputElement) =>
      new FormData(input.form!).getAll("objects"),
    );
    expect(formValues).toHaveLength(1);
    await page.screenshot({
      path: `${directory}/checkbox-${viewport.width}.png`,
      fullPage: false,
      animations: "disabled",
    });
    await page.keyboard.press("Escape");

    await page.getByRole("button", { name: "Memory", exact: true }).click();
    await openWorkspaceTool(page, "Library");
    await page.getByRole("button", { name: "Upload references", exact: true }).click();
    await page
      .getByLabel("Object name", { exact: true })
      .fill(`UI audit fixture ${viewport.width}`);
    const objects = await (await page.request.get("/api/objects")).json();
    const crop = await (
      await page.request.get("/api/evidence/" + objects[0].references[0].image_sha)
    ).body();
    await page
      .locator('input[type="file"]')
      .setInputFiles({ name: "reference.png", mimeType: "image/png", buffer: crop });
    expect(
      await page
        .locator('input[type="file"]')
        .evaluate((input: HTMLInputElement) => input.files?.[0]?.name),
    ).toBe("reference.png");
    await page.screenshot({
      path: `${directory}/upload-${viewport.width}.png`,
      fullPage: false,
      animations: "disabled",
    });
    await page.getByRole("button", { name: "Save to library", exact: true }).click();
    await expect(
      page.getByRole("heading", { name: `UI audit fixture ${viewport.width}`, exact: true }),
    ).toBeVisible();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
      true,
    );
  });
}
