import { expect, test, type Page } from "@playwright/test";
import { openWorkspaceTool } from "../../tests/acceptance/common/workspace-tools.mjs";

async function enter(page: Page) {
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await openWorkspaceTool(page, "3D World");
}

test("3D World shows honest disabled state when worker is off", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await enter(page);
  await expect(page.getByRole("heading", { name: "3D World", exact: true })).toBeVisible();
  await expect(
    page.getByText(
      "3D World worker disabled. Start Scout with PUPPYPI_WORLD_MODEL_ENABLED=1 and GPU worker running.",
      { exact: true },
    ),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Start stream" })).toBeDisabled();
});

for (const viewport of [
  { width: 1440, height: 900 },
  { width: 844, height: 390 },
]) {
  test(`3D World renders canvas, interactive placement, alignment, and sessions on ${viewport.width}`, async ({
    page,
  }) => {
    await page.setViewportSize(viewport);
    await page.route((u) => u.pathname === "/api/world-model", (route) =>
      route.fulfill({
        json: {
          local: {
            enabled: true,
            default_agent_id: "puppypi_1",
            streaming_agent_id: "puppypi_1",
            stream_state: "paused",
            stream_hz: 4.0,
            submitted_frames: 30,
            integrated_frames: 25,
            integrated_fps: 0.625,
            duplicate_skips: 2,
            last_frame_id: "f-30",
            last_step_ms: 190.5,
            last_error: null,
            last_alignment: null,
          },
          worker: {
            ready: true,
            map_id: "room_v1",
            frames: 30,
            world_keyframes: 6,
            map_keyframes: 30,
            gaussians: 65000,
            fps: 4.9,
            sessions: {
              puppypi_1: {
                agent_id: "puppypi_1",
                session_id: "s1",
                mode: "origin",
                state: "PAUSED",
                frames_processed: 30,
                lost_count: 0,
                active_kf_idx: 5,
                buffered_frames: 0,
                depth_seq: 4,
                depth_range_m: [0.35, 3.15],
                pose: { x: 0.4, y: 0.0, z: 0.8, yaw_deg: 12, pitch_deg: 0 },
              },
            },
          },
        },
      }),
    );
    await page.route((u) => u.pathname === "/api/world-model/checkpoints", (route) =>
      route.fulfill({
        json: { checkpoints: [{ name: "room_v1", resumable: true, num_keyframes: 30 }] },
      }),
    );
    await page.route((u) => u.pathname === "/api/world-model/scene", (route) =>
      route.fulfill({
        json: {
          points: [
            [0.0, 0.0, 2.0, 0.8, 0.2, 0.1],
            [0.5, 0.1, 2.2, 0.2, 0.6, 0.9],
          ],
          cameras: [{ kf_idx: 0, frame_id: 0, x: 0.0, y: 0.0, z: 0.0, yaw_deg: 0, pitch_deg: 0 }],
        },
      }),
    );
    await page.route((u) => u.pathname === "/api/world-model/nav-grid", (route) =>
      route.fulfill({
        json: {
          width: 4,
          height: 4,
          resolution: 0.1,
          origin_x: -0.2,
          origin_z: 0.0,
          cells: [
            [0, 0, 100, -1],
            [0, 0, 100, -1],
            [0, 0, 0, -1],
            [-1, -1, -1, -1],
          ],
          frontiers: [{ x: 0.15, z: 0.25, yaw_deg: 45, size_cells: 5 }],
        },
      }),
    );
    const tinyJpg =
      "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////wgALCAABAAEBAREA/8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPxA=";
    await page.route((u) => u.pathname === "/api/world-model/sessions/puppypi_1/depth", (route) =>
      route.fulfill({
        status: 200,
        headers: { "Content-Type": "image/jpeg", "X-Depth-Seq": "4", "X-Depth-Session": "s1", "X-Depth-Range": "[0.35,3.15]" },
        body: Buffer.from(tinyJpg, "base64"),
      }),
    );
    await page.route((u) => u.pathname === "/api/world-model/render", (route) =>
      route.fulfill({
        json: {
          jpeg_b64: tinyJpg,
          depth_jpeg_b64: tinyJpg,
          depth_range_m: [0.35, 3.15],
          coverage: 0.85,
          pose: { x: 0.3, y: 0.0, z: 0.7, yaw_deg: 10, pitch_deg: 0 },
        },
      }),
    );
    await page.route((u) => u.pathname === "/api/world-model/sessions/align", (route) =>
      route.fulfill({
        json: {
          accepted: true,
          inlier_count: 412,
          scale: 1.01,
          refined_pose: { x: 0.31, y: 0.0, z: 0.72, yaw_deg: 11.5, pitch_deg: 0 },
          rendered_preview_b64: tinyJpg,
        },
      }),
    );

    await enter(page);
    await expect(page.getByLabel("3D World Map Canvas")).toBeVisible();
    await expect(page.getByText("Gaussians: 65000", { exact: true })).toBeVisible();
    await expect(page.getByText("Map average 0.63 FPS", { exact: true })).toBeVisible();
    await expect(page.getByText("Worker compute 4.9 FPS", { exact: true })).toBeVisible();
    await expect(page.getByText(/^RGB · [0-9.]+ FPS$/)).toBeVisible();
    await expect(page.getByAltText("Live camera depth map")).toBeVisible();
    if (viewport.width === 844) {
      const canvas = page.getByLabel("3D World Map Canvas");
      await canvas.scrollIntoViewIfNeeded();
      await expect(canvas).toBeInViewport({ ratio: 0.999 });
      await expect(page.locator(".world-canvas-legend")).toBeInViewport({ ratio: 1 });
    }

    // Verify Top-Down canvas placement lands accurately under the clicked pixel (no bounds-shift drift)
    if (viewport.width === 1440) {
      const canvas = page.getByLabel("3D World Map Canvas");
      const box = await canvas.boundingBox();
      expect(box).not.toBeNull();
      const poseInputs = page.locator(".world-pose-inputs input");
      for (const [fx, fy, button] of [
        [0.12, 0.5, "left"],
        [0.88, 0.5, "right"],
        [0.5, 0.18, "left"],
      ] as const) {
        const cx = box!.x + box!.width * fx;
        const cy = box!.y + box!.height * fy;
        await page.mouse.click(cx, cy, { button });
        const x1 = Number(await poseInputs.nth(0).inputValue());
        const z1 = Number(await poseInputs.nth(2).inputValue());
        // Clicking the exact same pixel a second time must yield the exact same world coordinates
        await page.mouse.click(cx, cy, { button: "left" });
        const x2 = Number(await poseInputs.nth(0).inputValue());
        const z2 = Number(await poseInputs.nth(2).inputValue());
        expect(x2).toBeCloseTo(x1, 2);
        expect(z2).toBeCloseTo(z1, 2);
        // Solid orange Target circle center must be drawn at the clicked pixel (<= 3 CSS px)
        const orangeHitsNearClick = await canvas.evaluate(
          (el, { clientX, clientY }) => {
            const c = el as HTMLCanvasElement;
            const ctx = c.getContext("2d");
            if (!ctx) return 0;
            const rect = c.getBoundingClientRect();
            const px = Math.round((clientX - rect.left) * (c.width / rect.width));
            const py = Math.round((clientY - rect.top) * (c.height / rect.height));
            const r = Math.max(3, Math.round(3 * (c.width / rect.width)));
            const img = ctx.getImageData(Math.max(0, px - r), Math.max(0, py - r), r * 2 + 1, r * 2 + 1).data;
            let hits = 0;
            for (let i = 0; i < img.length; i += 4) {
              if (Math.abs(img[i] - 251) <= 3 && Math.abs(img[i + 1] - 146) <= 3 && Math.abs(img[i + 2] - 60) <= 3) {
                hits++;
              }
            }
            return hits;
          },
          { clientX: cx, clientY: cy },
        );
        expect(orangeHitsNearClick).toBeGreaterThan(8);
      }

      // Middle-mouse drag pans 2D Top-Down without breaking exact pixel placement, and pans 3D Orbit
      const midX = box!.x + box!.width * 0.5;
      const midY = box!.y + box!.height * 0.5;
      await page.mouse.click(midX, midY);
      const xBeforePan = Number(await poseInputs.nth(0).inputValue());
      await page.mouse.move(midX, midY);
      await page.mouse.down({ button: "middle" });
      await page.mouse.move(midX + 60, midY + 30, { steps: 4 });
      await page.mouse.up({ button: "middle" });
      await expect(page.getByRole("button", { name: "Center", exact: true })).toBeVisible();
      await page.mouse.click(midX, midY);
      const xAfterPan = Number(await poseInputs.nth(0).inputValue());
      expect(xAfterPan).toBeLessThan(xBeforePan - 0.1);
      await page.getByRole("button", { name: "Center", exact: true }).click();
      await expect(page.getByRole("button", { name: "Center", exact: true })).toHaveCount(0);

      await page.getByRole("button", { name: "3D Orbit", exact: true }).click();
      await page.mouse.move(midX, midY);
      await page.mouse.down({ button: "middle" });
      await page.mouse.move(midX + 50, midY - 25, { steps: 4 });
      await page.mouse.up({ button: "middle" });
      await expect(page.getByRole("button", { name: "Center", exact: true })).toBeVisible();
      await page.getByRole("button", { name: "Center", exact: true }).click();
    }

    await page.getByRole("button", { name: "Render 3DGS view" }).click();
    await expect(page.getByAltText("3DGS rendered pose preview")).toBeVisible();
    await page.getByRole("button", { name: "Depth", exact: true }).click();
    await expect(page.getByAltText("3DGS rendered depth preview")).toBeVisible();
    await page.getByRole("button", { name: "Align at UI pose" }).click();
    await expect(page.getByText("ACCEPTED · inliers=412 · scale=1.010", { exact: true })).toBeVisible();
  });
}

test("3D World surfaces visual tracking loss and rejected alignment clearly", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.route((u) => u.pathname === "/api/world-model", (route) =>
    route.fulfill({
      json: {
        local: {
          enabled: true,
          default_agent_id: "puppypi_1",
          streaming_agent_id: "puppypi_1",
          stream_state: "streaming",
          stream_hz: 4.0,
          submitted_frames: 150,
          integrated_frames: 12,
          lost_frames: 131,
          blur_skips: 7,
          duplicate_skips: 10,
          last_frame_id: "f-150",
          last_step_ms: 900.0,
          last_error: null,
          last_alignment: { accepted: false, reason: "INSUFFICIENT_MATCHES" },
        },
        worker: {
          ready: true,
          map_id: "room_v1",
          frames: 140,
          world_keyframes: 12,
          map_keyframes: 12,
          gaussians: 95000,
          fps: 2.0,
          sessions: {
            puppypi_1: {
              agent_id: "puppypi_1",
              session_id: "s1",
              mode: "origin",
              state: "ACTIVE",
              frames_processed: 12,
              lost_count: 132,
              consecutive_lost: 128,
              last_lost: true,
              active_kf_idx: 11,
              buffered_frames: 0,
              pose: { x: 0.0, y: 0.0, z: 0.5, yaw_deg: 35, pitch_deg: 0 },
            },
          },
        },
      },
    }),
  );
  await page.route((u) => u.pathname === "/api/world-model/checkpoints", (route) => route.fulfill({ json: { checkpoints: [] } }));
  await page.route((u) => u.pathname === "/api/world-model/scene", (route) => route.fulfill({ json: { points: [], cameras: [] } }));
  await page.route((u) => u.pathname === "/api/world-model/nav-grid", (route) =>
    route.fulfill({ json: { width: 0, height: 0, resolution: 0.05, origin_x: 0, origin_z: 0, cells: [], frontiers: [] } }),
  );
  await enter(page);
  await expect(page.getByText("Lost: 128", { exact: true })).toBeVisible();
  await expect(page.getByLabel("Mapping results")).toContainText("Unmatched 131");
  await expect(page.getByText(/Tracker misses 132/)).toBeVisible();
  await expect(page.getByText(/Visual tracking lost \(128 unmatched frames/)).toBeVisible();
  await expect(page.getByText("LOST", { exact: true })).toBeVisible();
  await expect(page.getByText("REJECTED · INSUFFICIENT_MATCHES", { exact: true })).toBeVisible();
  const canvas = page.getByLabel("3D World Map Canvas");
  await expect(canvas).toHaveAttribute("aria-description", "puppypi_1 (LOST · last pose)");
  await page.getByRole("button", { name: "3D Orbit", exact: true }).click();
  await expect(canvas).toHaveAttribute("aria-description", "puppypi_1 (LOST · last pose)");
  await page.getByRole("button", { name: "3DGS View", exact: true }).click();
  await expect(page.getByRole("button", { name: "Snap to last pose" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Snap to robot" })).toHaveCount(0);
});

test("3DGS View supports interactive drag look, WASD move, and snap to robot", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const renderCalls: Array<{ x: number; y: number; z: number; yaw_deg: number; pitch_deg: number; width?: number }> = [];
  const tinyJpg =
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////wgALCAABAAEBAREA/8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPxA=";

  await page.route((u) => u.pathname === "/api/world-model", (route) =>
    route.fulfill({
      json: {
        local: {
          enabled: true,
          default_agent_id: "puppypi_1",
          streaming_agent_id: null,
          stream_state: "idle",
          stream_hz: 4.0,
          submitted_frames: 10,
          duplicate_skips: 0,
          last_frame_id: null,
          last_step_ms: null,
          last_error: null,
          last_alignment: null,
        },
        worker: {
          ready: true,
          map_id: "room_v1",
          frames: 10,
          world_keyframes: 4,
          map_keyframes: 10,
          gaussians: 50000,
          fps: 1.5,
          sessions: {
            puppypi_1: {
              agent_id: "puppypi_1",
              session_id: "s1",
              mode: "origin",
              state: "ACTIVE",
              frames_processed: 10,
              lost_count: 0,
              active_kf_idx: 3,
              buffered_frames: 0,
              pose: { x: 0.4, y: 0.0, z: 0.8, yaw_deg: 12, pitch_deg: 0 },
            },
          },
        },
      },
    }),
  );
  await page.route((u) => u.pathname === "/api/world-model/checkpoints", (route) => route.fulfill({ json: { checkpoints: [] } }));
  await page.route((u) => u.pathname === "/api/world-model/scene", (route) => route.fulfill({ json: { points: [], cameras: [] } }));
  await page.route((u) => u.pathname === "/api/world-model/nav-grid", (route) =>
    route.fulfill({ json: { width: 0, height: 0, resolution: 0.05, origin_x: 0, origin_z: 0, cells: [], frontiers: [] } }),
  );
  await page.route((u) => u.pathname === "/api/world-model/render", async (route) => {
    const body = route.request().postDataJSON();
    renderCalls.push(body);
    await route.fulfill({
      json: { jpeg_b64: tinyJpg, depth_jpeg_b64: tinyJpg, coverage: 0.9, pose: body },
    });
  });

  await enter(page);
  await page.getByRole("button", { name: "3DGS View", exact: true }).click();
  const vp = page.getByRole("application", { name: "Interactive 3DGS Render Viewport" });
  await expect(vp).toBeVisible();
  await expect(page.getByAltText("3DGS rendered pose preview")).toHaveCount(2);
  expect(renderCalls.length).toBeGreaterThanOrEqual(1);

  await page.getByRole("button", { name: "Snap to robot" }).click();
  const poseInputs = page.locator(".world-pose-inputs input");
  await expect(poseInputs.nth(0)).toHaveValue("0.4");
  await expect(poseInputs.nth(2)).toHaveValue("0.8");

  const box = await vp.boundingBox();
  expect(box).not.toBeNull();
  await page.mouse.move(box!.x + box!.width / 2, box!.y + box!.height / 2);
  await page.mouse.down();
  await page.mouse.move(box!.x + box!.width / 2 - 40, box!.y + box!.height / 2 + 20, { steps: 4 });
  await page.mouse.up();
  const yawAfterDrag = Number(await poseInputs.nth(3).inputValue());
  expect(yawAfterDrag).toBeGreaterThan(15);

  await vp.press("w");
  const zAfterMove = Number(await poseInputs.nth(2).inputValue());
  expect(zAfterMove).toBeGreaterThan(0.9);

  // Middle-mouse drag inside 3DGS View pans camera laterally/vertically without rotating Yaw
  const xBeforeMid = Number(await poseInputs.nth(0).inputValue());
  await page.mouse.move(box!.x + box!.width / 2, box!.y + box!.height / 2);
  await page.mouse.down({ button: "middle" });
  await page.mouse.move(box!.x + box!.width / 2 + 50, box!.y + box!.height / 2 + 25, { steps: 4 });
  await page.mouse.up({ button: "middle" });
  const xAfterMid = Number(await poseInputs.nth(0).inputValue());
  const yawAfterMid = Number(await poseInputs.nth(3).inputValue());
  expect(Math.abs(xAfterMid - xBeforeMid)).toBeGreaterThan(0.05);
  expect(yawAfterMid).toBeCloseTo(yawAfterDrag, 1);

  // Fullscreen expands the map stage across the viewport and keeps fly pad translation active
  await page.getByRole("button", { name: "Fullscreen", exact: true }).click();
  const stage = page.locator(".world-map-stage.is-fullscreen");
  await expect(stage).toBeVisible();
  const fsBox = await stage.boundingBox();
  expect(fsBox!.height).toBeGreaterThanOrEqual(850);
  await page.getByRole("button", { name: "↑ W", exact: true }).click();
  const zAfterPad = Number(await poseInputs.nth(2).inputValue());
  expect(zAfterPad).toBeGreaterThan(zAfterMove);
  await page.getByRole("button", { name: "Exit fullscreen", exact: true }).click();
  await expect(page.locator(".world-map-stage.is-fullscreen")).toHaveCount(0);
});

test("paused depth recovers a failed read and rejects the old session after replacement", async ({ page }) => {
  // Transport interleavings only. The full ROS/Gazebo acceptance runs use the GPU response bytes.
  let session = "initial";
  let seq = 1;
  let attempts = 0;
  let delayed = false;
  let unblock!: () => void;
  const blocked = new Promise<void>((resolve) => { unblock = resolve; });
  await page.route((u) => u.pathname === "/api/world-model", (route) => route.fulfill({
    json: {
      local: { enabled: true, default_agent_id: "puppypi_1", stream_state: "paused" },
      worker: { ready: true, map_id: "room", map_instance_id: session, frames: 1, gaussians: 0,
        sessions: { puppypi_1: {
          agent_id: "puppypi_1", session_id: session, state: "PAUSED", mode: "origin",
          frames_processed: 1, lost_count: 0, active_kf_idx: 0, buffered_frames: 0, depth_seq: seq,
        } },
      },
    },
  }));
  await page.route((u) => u.pathname === "/api/world-model/checkpoints", (route) =>
    route.fulfill({ json: { checkpoints: [] } }));
  await page.route((u) => u.pathname === "/api/world-model/sessions/puppypi_1/depth", async (route) => {
    const params = new URL(route.request().url()).searchParams;
    const id = params.get("session_id")!;
    const next = Number(params.get("after_seq")) + 1;
    if (++attempts === 1) return route.fulfill({ status: 503 });
    const jpeg = await page.request.get("/api/frame.jpg");
    if (id === "initial" && next === 2) {
      delayed = true;
      await blocked;
    }
    await route.fulfill({
      headers: { "Content-Type": "image/jpeg", "X-Depth-Session": id,
        "X-Depth-Seq": String(next), "X-Depth-Frame-Id": id + "-" + next,
        "X-Depth-Range": id === "initial" ? "[0.6,2.2]" : "[0.8,3.4]" },
      body: await jpeg.body(),
    });
  });
  try {
    await enter(page);
    const preview = page.getByAltText("Live camera depth map");
    await expect(preview).toHaveAttribute("data-frame-id", "initial-1", { timeout: 7000 });
    seq = 2;
    await expect.poll(() => delayed).toBe(true);
    await expect(preview).toHaveAttribute("data-frame-id", "initial-1");
    await expect(page.getByText("0.60–2.20 m", { exact: true })).toBeVisible();
    session = "new-room";
    seq = 1;
    await expect(preview).toHaveAttribute("data-frame-id", "new-room-1");
    unblock();
    await page.waitForTimeout(400);
    await expect(preview).toHaveAttribute("data-frame-id", "new-room-1");
    await expect(page.getByText("0.80–3.40 m", { exact: true })).toBeVisible();
    expect(await preview.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0);
    expect(attempts).toBe(4);
  } finally {
    unblock();
  }
});
