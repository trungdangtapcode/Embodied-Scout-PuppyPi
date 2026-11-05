import { test, expect } from "@playwright/test";

async function enter(page: import("@playwright/test").Page) {
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  await expect(page.getByRole("button", { name: "Arm controls", exact: true })).toBeEnabled();
}

for (const width of [667, 900, 1440]) {
  test(`latched simulator fault explains disabled Arm without requiring a rejected command at ${width}`, async ({
    page,
  }) => {
    await page.setViewportSize({
      width,
      height: width === 1440 ? 1000 : width === 900 ? 420 : 375,
    });
    const commands: string[] = [];
    // Synthetic transport fault injection; never actuates or qualifies Gazebo.
    await page.routeWebSocket("**/api/live", (socket) => {
      const server = socket.connectToServer();
      socket.onMessage((message) => {
        commands.push(JSON.parse(String(message)).type);
        server.send(message);
      });
      server.onMessage((message) => {
        const value = JSON.parse(String(message));
        if (value.type === "status") {
          value.mode = "simulation";
          value.control.ready = false;
          value.simulation = {
            fault: "LOCOMOTION_FAILED: INVALID_OR_MISSED_CONTROL_PERIOD",
            control_failure_context: {
              sim_dt_s: 0.21,
              joint_age_s: 0.0016,
              wall_unix_ns: 1793820827063526396,
              maximum_step_s: 0.08,
            },
          };
        }
        socket.send(JSON.stringify(value));
      });
    });
    await page.goto("/");
    await page.getByLabel("Pairing code").fill("synthetic-browser-test");
    await page.getByRole("button", { name: "Open Field Console" }).click();
    await page.getByRole("button", { name: "Drive", exact: true }).click();
    await expect(page.getByAltText("Robot camera view")).toBeVisible();
    const fault = page.getByRole("alert", { name: "Simulation control fault" });
    await expect(fault).toContainText("LOCOMOTION_FAILED: INVALID_OR_MISSED_CONTROL_PERIOD");
    await expect(fault).toContainText("Restart the simulator session");
    await expect(page.locator(".drive-camera-authority")).toContainText("Simulation control fault");
    await expect(page.getByRole("button", { name: "Arm controls", exact: true })).toBeDisabled();
    await fault.getByText("Fault timing", { exact: true }).click();
    await expect(fault).toContainText("210 ms / Limit: 80 ms");
    await expect(fault).toContainText("Joint feedback age: 1.6 ms");
    await expect(fault).toContainText("2026-11-04T19:33:47");
    for (const action of ["Arm controls", "STOP", "Forward", "Reverse"])
      await expect(page.getByRole("button", { name: action, exact: true })).toBeInViewport({
        ratio: 1,
      });
    expect(await page.evaluate(() => document.documentElement.scrollHeight <= innerHeight)).toBe(
      true,
    );
    await page.screenshot({ path: `../runs/2026-11-05-phone-unavailable/fault-${width}.png` });
    expect(commands).not.toContain("arm");
    expect(commands).not.toContain("drive");
  });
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
