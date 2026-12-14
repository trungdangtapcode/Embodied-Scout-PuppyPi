import { test, expect } from "@playwright/test";

test("a console notice can be dismissed without moving the Drive camera", async ({ page }) => {
  await page.setViewportSize({ width: 896, height: 414 });
  await enter(page);
  const camera = page.getByAltText("Robot camera view");
  const original = await camera.boundingBox();
  expect(original).toBeTruthy();
  await page.route("**/api/stop", (route) => route.abort("failed"));
  await page.getByRole("button", { name: "STOP", exact: true }).click();
  const dismiss = page.getByLabel("Dismiss notification");
  await expect(dismiss).toBeInViewport({ ratio: 1 });
  await expect(page.getByText(/stop request could not be confirmed/)).toBeVisible();
  expect(await camera.boundingBox()).toEqual(original);
  await dismiss.click();
  await expect(dismiss).toHaveCount(0);
  expect(await camera.boundingBox()).toEqual(original);
});

async function enter(page: import("@playwright/test").Page) {
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  await expect(page.getByRole("button", { name: "Arm controls", exact: true })).toBeEnabled();
}

for (const clipboardAllowed of [true, false]) {
  test(`Drive copies the primary stale-control error after late packets (${clipboardAllowed ? "clipboard" : "manual selection"})`, async ({ page, context }) => {
    if (clipboardAllowed) {
      await context.grantPermissions(["clipboard-read", "clipboard-write"]);
    } else {
      await page.addInitScript(() => {
        Object.defineProperty(navigator, "clipboard", { value: { writeText: async () => {
          throw new DOMException("Denied", "NotAllowedError");
        } } });
      });
    }
    let injected = false;
    let readyAgain = false;
    await page.routeWebSocket("**/api/live", (socket) => {
      const server = socket.connectToServer();
      socket.onMessage((message) => {
        const value = JSON.parse(String(message));
        if (value.type !== "drive" || (!value.forward && !value.turn)) {
          server.send(message);
        } else if (!injected) {
          injected = true;
          socket.send(JSON.stringify({type: "error", code: "STALE_CONTROL",
            control_reason: "stale_command", message: "Motion arrived after its deadline."}));
          socket.send(JSON.stringify({type: "error", code: "NOT_CONTROLLER",
            control_reason: "stale_command", message: "Arm a new control session before driving."}));
        }
      });
      server.onMessage((message) => {
        const status = JSON.parse(String(message));
        if (injected && status.type === "status") {
          status.control.ready = readyAgain;
          status.control.armed = false;
        }
        socket.send(JSON.stringify(status));
      });
    });
    await page.setViewportSize({width: 900, height: 420});
    await enter(page);
    await page.getByRole("button", {name: "Arm controls", exact: true}).click();
    const forward = page.getByRole("button", {name: "Forward", exact: true});
    await expect(forward).toBeEnabled();
    const camera = page.locator(".camera-image");
    const before = await camera.boundingBox();
    expect(before?.height).toBeGreaterThan(150);
    await forward.hover();
    await page.mouse.down();
    const banner = page.locator(".drive-failure");
    await expect(banner).toContainText("STALE_CONTROL: Motion arrived after its deadline.");
    expect(await camera.boundingBox()).toEqual(before);
    await expect(banner).toBeInViewport({ ratio: 1 });
    await expect(banner.getByRole("button", { name: "Copy error" })).toBeInViewport({ ratio: 1 });
    await page.mouse.up();
    await expect(banner).not.toContainText("NOT_CONTROLLER");
    await expect(forward).toBeDisabled();
    const waiting = "Wait for a fresh control update, then arm again.";
    await expect(banner).toContainText(waiting);
    await banner.getByRole("button", {name: "Copy error"}).click();
    const expected = "STALE_CONTROL: Motion arrived after its deadline.\n" + waiting;
    if (clipboardAllowed) {
      await expect(banner.getByRole("button", {name: "Copied", exact: true})).toBeVisible();
      expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(expected);
    } else {
      const text = banner.getByRole("textbox", {name: "Error details. Select and copy this text."});
      await expect(text).toBeFocused();
      await expect(text).toHaveValue(expected);
      expect(await text.evaluate((node) => (node as HTMLTextAreaElement).selectionEnd)).toBe(expected.length);
      readyAgain = true;
      await expect(banner).toContainText("Press Arm controls to continue.");
      await expect(text).toBeFocused();
      await expect(text).toHaveValue(expected);
    }
  });
}

test("Drive can copy a zero-acknowledged host fault after reload", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.routeWebSocket("**/api/live", (socket) => {
    const server = socket.connectToServer();
    server.onMessage((message) => {
      const status = JSON.parse(String(message));
      if (status.type === "status") {
        status.control.reason = "command_expired";
        status.control.stop_acknowledged = true;
      }
      socket.send(JSON.stringify(status));
    });
  });
  await enter(page);
  await page.reload();
  await page.getByRole("button", {name: "Drive", exact: true}).click();
  const banner = page.locator(".drive-failure");
  await expect(banner).toContainText("command_expired: Control lease expired.");
  await banner.getByRole("button", {name: "Copy error"}).click();
  await expect(banner.getByRole("button", {name: "Copied", exact: true})).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain("command_expired: Control lease expired.");
});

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
    await expect(fault).toContainText("Simulator controller stopped");
    await expect(fault).toContainText("Restart the simulator session");
    await expect(page.locator(".drive-camera-authority")).toContainText("Simulation control fault");
    await expect(page.getByRole("button", { name: "Arm controls", exact: true })).toBeDisabled();
    await fault.getByText("Fault timing", { exact: true }).click();
    await expect(fault).toContainText("LOCOMOTION_FAILED: INVALID_OR_MISSED_CONTROL_PERIOD");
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

test("SDK timeout overtakes the arm-again error during a held input", async ({ page }) => {
  await page.setViewportSize({ width: 667, height: 375 });
  let injectTimeout = false;
  let driveCount = 0;
  await page.routeWebSocket("**/api/live", (socket) => {
    const server = socket.connectToServer();
    let injected = false;
    socket.onMessage((message) => {
      if (JSON.parse(String(message)).type === "drive") driveCount++;
      server.send(message);
    });
    server.onMessage((message) => {
      const value = JSON.parse(String(message));
      if (injectTimeout && value.type === "status") {
        value.mode = "simulation";
        value.simulation = { fault: "LOCOMOTION_FAILED: ORIGINAL_SDK_FAILED: timed out" };
        socket.send(JSON.stringify(value));
        if (!injected) {
          injected = true;
          socket.send(
            JSON.stringify({
              type: "error",
              code: "NOT_CONTROLLER",
              message: "Arm a new control session before driving.",
            }),
          );
        }
        return;
      }
      socket.send(message);
    });
  });
  await enter(page);
  await page.getByRole("button", { name: "Arm controls", exact: true }).click();
  const forward = page.getByRole("button", { name: "Forward", exact: true });
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  await expect(page.getByLabel("Control feedback")).toContainText("Forward held");
  await expect.poll(() => driveCount).toBeGreaterThan(0);
  injectTimeout = true;
  const fault = page.getByRole("alert", { name: "Simulation control fault" });
  await expect(fault).toContainText("Simulator controller timed out");
  await expect(fault).toContainText("Restart the simulator session on the host");
  await expect(page.getByRole("button", { name: "Arm controls", exact: true })).toBeDisabled();
  await expect(forward).toBeDisabled();
  await expect(page.getByRole("button", { name: "STOP", exact: true })).toBeEnabled();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await expect(
    page.getByText("Arm a new control session before driving.", { exact: true }),
  ).toHaveCount(0);
  const finalDriveCount = driveCount;
  await page.mouse.up();
  await page.getByRole("button", { name: "STOP", exact: true }).click();
  await expect
    .poll(
      async () => (await (await page.request.get("/api/state")).json()).control.stop_acknowledged,
    )
    .toBe(true);
  expect(driveCount).toBe(finalDriveCount);
  await page.screenshot({ path: "../runs/2026-11-19-phone-control/drive-sdk-timeout-667.png" });
});

test("a physical drive limit clears held input without showing transport recovery", async ({ page }) => {
  let driveCount = 0;
  // Inject the physical relay outcome for browser presentation only.
  await page.routeWebSocket("**/api/live", (socket) => {
    const server = socket.connectToServer();
    socket.onMessage((message) => {
      const value = JSON.parse(String(message));
      if (value.type !== "drive" || (!value.forward && !value.turn)) {
        server.send(message);
        return;
      }
      if (++driveCount === 1) {
        socket.send(JSON.stringify({
          type: "error",
          code: "NOT_CONTROLLER",
          message: "Arm a new control session before driving.",
          control_reason: "commissioning_burst_ended",
        }));
      }
    });
    server.onMessage((message) => {
      const value = JSON.parse(String(message));
      if (driveCount && value.type === "status") {
        value.mode = "physical";
        value.control.armed = false;
        value.control.owned = false;
        value.control.reason = "commissioning_burst_ended";
        socket.send(JSON.stringify(value));
      } else {
        socket.send(message);
      }
    });
  });
  await enter(page);
  const arm = page.getByRole("button", { name: "Arm controls", exact: true });
  await arm.click();
  const forward = page.getByRole("button", { name: "Forward", exact: true });
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  await expect(page.getByText("Drive limit reached. Release the input, then arm again.")).toBeVisible();
  await expect(forward).toBeDisabled();
  await expect(page.getByRole("button", { name: "Recover connection" })).toHaveCount(0);
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await page.mouse.up();
  await expect(arm).toBeEnabled();
  expect(driveCount).toBe(1);
});

test("WonderPi Normal requires a matching relay before full-scale Forward", async ({ page }) => {
  let relayMatches = false;
  let forward = 0;
  // Browser presentation fixture. The TCP/ROS adapter has a separate regression.
  await page.routeWebSocket("**/api/live", (socket) => {
    const server = socket.connectToServer();
    socket.onMessage((message) => {
      const value = JSON.parse(String(message));
      if (value.type === "drive" && value.forward) forward = value.forward;
      server.send(message);
    });
    server.onMessage((message) => {
      const value = JSON.parse(String(message));
      if (value.type === "status") {
        value.mode = "physical";
        value.control.profile = "ros1_wonderpi_normal_v1";
        value.control.profile_mismatch = !relayMatches;
        value.control.ready = relayMatches && value.control.ready;
      }
      socket.send(JSON.stringify(value));
    });
  });
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  const arm = page.getByRole("button", { name: "Arm controls", exact: true });
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await expect(page.getByText("Drive locked. Start the robot relay with the matching control profile.")).toBeVisible();
  await expect(arm).toBeDisabled();
  relayMatches = true;
  await expect(page.getByText("Hiwonder autogait · RGB")).toBeVisible();
  await arm.click();
  const button = page.getByRole("button", { name: "Forward", exact: true });
  await expect(button).toBeEnabled();
  await button.hover();
  await page.mouse.down();
  await expect.poll(() => forward).toBe(1);
  await page.mouse.up();
});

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

for (const [width, height] of [[667, 375], [900, 420], [1440, 990]]) {
  test(`a recovery action leaves the camera stationary at ${width}`, async ({ page }, info) => {
    await page.setViewportSize({ width, height });
    // Presentation injection only. The Gazebo suite measures the actual SDK separately.
    let phase = "healthy";
    await page.routeWebSocket("**/api/live", (socket) => {
      const server = socket.connectToServer();
      socket.onMessage((message) => server.send(message));
      server.onMessage((message) => {
        const value = JSON.parse(String(message));
        if (value.type === "status" && phase !== "healthy") {
          value.control.ready = false;
          if (phase === "stopping") {
            value.control.armed = true;
            value.control.owned = true;
          } else {
            value.mode = "simulation";
            value.simulation = {
              fault: "LOCOMOTION_FAILED: ORIGINAL_SDK_FAILED: timed out",
              backend_status: { last_rpc_timeout: { elapsed_s: 0.05017, limit_s: 0.05, stage: "response_received_late" } },
              recovery: { available: true, state: "idle" },
            };
          }
        }
        socket.send(JSON.stringify(value));
      });
    });
    await enter(page);
    const camera = page.getByAltText("Robot camera view");
    await expect(camera).toBeVisible();
    const before = await camera.boundingBox();
    phase = "stopping";
    await expect(page.locator(".drive-camera-authority")).toContainText("Waiting for stop confirmation");
    phase = "fault";
    const alert = page.getByRole("alert", { name: "Simulation control fault" });
    const recover = alert.getByRole("button", { name: "Recover controller" });
    await expect(recover).toBeInViewport({ ratio: 1 });
    await expect(alert.getByRole("button", { name: "Copy error" })).toBeInViewport({ ratio: 1 });
    expect(await camera.boundingBox()).toEqual(before);
    await page.screenshot({ path: info.outputPath("recovery.png") });
    await alert.getByText("Fault timing", { exact: true }).click();
    await expect(alert).toContainText("50.2 ms");
    expect(await camera.boundingBox()).toEqual(before);
    for (const name of ["Arm controls", "STOP", "Forward", "Reverse"]) {
      await expect(page.getByRole("button", { name, exact: true })).toBeInViewport({ ratio: 1 });
    }
    phase = "healthy";
    await expect(alert).toHaveCount(0);
    expect(await camera.boundingBox()).toEqual(before);
  });
}
