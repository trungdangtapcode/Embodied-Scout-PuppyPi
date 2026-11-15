import { test, expect } from "@playwright/test";

// Explicit presentation fixture. This does not run SDK/Gazebo or qualify motion.
for (const ready of [true, false]) {
  test(`simulation source disclosure requires policy/profile metadata (${ready})`, async ({ page }) => {
    await page.routeWebSocket("**/api/live", (browser) => {
      const server = browser.connectToServer();
      server.onMessage((raw) => {
        const message = JSON.parse(String(raw));
        if (message.type === "status") {
          message.mode = "simulation";
          message.simulation = {
            backend: "hiwonder_sdk_qemu_v1",
            physical_model: "puppypi_published_specs_v1",
            camera_model: ready ? "pi_backup_brown_v1" : undefined,
            fault: null,
            backend_status: {
              profile: "original_joystick_autogait_Stand_GaitConfigFast_v1",
              callback: "VelocityAutogaitFun",
              servo_policy: ready ? { method: "original_sdk_output_and_board_setPulse_v1" } : undefined,
            },
          };
        }
        browser.send(JSON.stringify(message));
      });
    });
    await page.goto("/");
    await page.getByLabel("Pairing code").fill("synthetic-browser-test");
    await page.getByRole("button", { name: "Open Field Console" }).click();
    await expect(page.getByAltText("Robot camera view")).toBeVisible();
    await page.getByRole("button", { name: "Source", exact: true }).click();
    const policy = page.getByText("Actual SDK pulses through original board clipping/rejection; virtual targets, not measured joints.", { exact: false });
    const camera = page.getByText("Gazebo projection + OpenCV lens distortion from backed-up calibration; physical mount unverified.", { exact: false });
    if (ready) {
      await expect(policy).toBeVisible();
      await expect(camera).toBeVisible();
      for (const size of [{ width: 1440, height: 900 }, { width: 900, height: 420 }]) {
        await page.setViewportSize(size);
        await page.evaluate(() => {
          let label = document.querySelector("#fixture-provenance");
          if (!label) {
            label = document.createElement("div");
            label.id = "fixture-provenance";
            (label as HTMLElement).style.cssText = "position:fixed;z-index:99999;bottom:0;left:0;background:#fff;color:#000;padding:8px;font:12px sans-serif";
            label.textContent = "SYNTHETIC UI FIXTURE — no SDK, Gazebo or robot execution";
            document.body.appendChild(label);
          }
        });
        await page.screenshot({ path: `../runs/2026-11-16-claude-continuation/ui-source-fixture-${size.width}.png` });
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      }
    } else {
      await expect(policy).toHaveCount(0);
      await expect(camera).toHaveCount(0);
      await expect(page.getByText(/Servo target policy.*Unavailable/)).toBeVisible();
    }
  });
}
