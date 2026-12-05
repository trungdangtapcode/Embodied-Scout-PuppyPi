import { chromium, expect } from "@playwright/test";
import fs from "node:fs/promises";
import path from "node:path";
const [base, output] = process.argv.slice(2);
const token = process.env.PUPPYPI_OPERATOR_TOKEN;
const browser = await chromium.launch({ headless: true });
const viewport = { width: 1440, height: 1000 };
let page = await browser.newPage({ viewport });

async function pair(view) {
  await view.goto(base);
  await view.getByLabel("Pairing code").fill(token);
  await view.getByRole("button", { name: "Open Field Console" }).click();
  await expect(view.getByRole("heading", { name: "Observe", level: 1, exact: true })).toBeVisible();
}

async function signOut(view) {
  const loggedOut = view.waitForResponse(response =>
    response.url() === base + "/api/session" && response.request().method() === "DELETE");
  await view.getByRole("dialog", { name: "Console settings" })
    .getByRole("button", { name: "Sign out this device", exact: true }).click();
  expect((await loggedOut).status()).toBe(200);
  await expect(view.getByLabel("Pairing code")).toBeVisible();
  const session = await view.request.get(base + "/api/session");
  try {
    expect(session.status()).toBe(401);
  } finally {
    await session.dispose();
  }
}

async function controlSample(view = page) {
  const response = await view.request.get(base + "/api/state");
  try {
    expect(response.ok()).toBe(true);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

async function observeAuthorExpiry(author, observer, cookie, movingAtExpiry) {
  const deadline = cookie.expires * 1000 + 2500;
  const samples = [];
  let rejectedAt;
  let stoppedAt;
  const originalSession = { Cookie: `${cookie.name}=${cookie.value}` };
  while (Date.now() < deadline) {
    const [session, state] = await Promise.all([
      fetch(base + "/api/session", { headers: originalSession }),
      controlSample(observer),
    ]);
    const at = Date.now();
    const status = session.status;
    await session.body?.cancel();
    expect([200, 401]).toContain(status);
    rejectedAt ??= status === 401 ? at : undefined;
    const { control, camera, server_time } = state;
    samples.push({ at, status, server_time, control, frameId: camera.frame_id });
    if (rejectedAt && !control.armed && control.stop_acknowledged && !hasMotion(control.command)) {
      stoppedAt = at;
      break;
    }
    if (rejectedAt && at - rejectedAt > 1500) break;
    await new Promise(resolve => setTimeout(resolve, 35));
  }
  const after = await controlSample(observer);
  await fs.writeFile(path.join(output, "author-expiry.json"), JSON.stringify({
    cookieExpiresAt: cookie.expires * 1000, rejectedAt, stoppedAt, samples,
  }, null, 2));
  await expect(author.getByLabel("Pairing code")).toBeVisible();
  expect(rejectedAt, "The host must reject the original author session.").toBeDefined();
  if (!movingAtExpiry) {
    expect(samples.every(({ control }) => !control.armed && !hasMotion(control.command)),
      "The robot must stay disarmed when the author expires before Arm.").toBe(true);
    return after;
  }
  const beforeExpiry = samples.filter(sample => sample.status === 200).at(-1);
  expect(beforeExpiry?.control.armed && hasMotion(beforeExpiry.control.command),
    "The worker must be moving immediately before the author expires.").toBe(true);
  expect(stoppedAt, "The host must acknowledge zero after author expiry.").toBeDefined();
  expect(stoppedAt - rejectedAt, "Time from 401 observation to acknowledged zero").toBeLessThan(1000);
  expect(after.control.reason).toBe("search_owner_session_ended");
  expect(after.control.last_ack_at).not.toBe(beforeExpiry.control.last_ack_at);
  return after;
}

function hasMotion({ vx_cm_s, vy_cm_s, yaw_rate_rad_s }) {
  return [vx_cm_s, vy_cm_s, yaw_rate_rad_s].some(value => value !== 0);
}

async function waitForMotion(before) {
  let moving;
  await expect.poll(async () => {
    moving = await controlSample();
    return moving.control.armed && hasMotion(moving.control.command) &&
      (!before || moving.camera.frame_id !== before.camera.frame_id);
  }, { timeout: 30000 }).toBe(true);
  return moving;
}

async function observeStoppedCamera(after) {
  const durationMs = 5000;
  const started = performance.now();
  const samples = [];
  while (performance.now() - started < durationMs) {
    const { control, camera, server_time } = await controlSample();
    samples.push({ camera, control, server_time });
    await fs.writeFile(path.join(output, "stop-observation.json"), JSON.stringify({
      samples,
      elapsedMs: performance.now() - started,
      durationMs,
    }, null, 2));
    expect(control.armed).toBe(false);
    expect(control.stop_acknowledged).toBe(true);
    expect(hasMotion(control.command)).toBe(false);
    await new Promise(resolve => setTimeout(resolve, 200));
  }
  expect(samples.some(({ camera }) => camera.fresh && camera.frame_id !== after.camera.frame_id)).toBe(true);
}

try {
  const errors = [];
  const action = process.env.PUPPYPI_SEARCH_EVAL_ACTION;
  const expiryAction = action === "expire-author" || action === "expire-author-before-arm";
  page.on("pageerror", (error) => errors.push(error.message));
  await pair(page);
  const authorCookie = expiryAction
    ? (await page.context().cookies()).find(cookie => cookie.name === "puppypi_session")
    : null;
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  const enrollment = JSON.parse(
    await fs.readFile(path.join(output, "references", "enrollment.json"), "utf8"),
  );
  for (const { name, files } of enrollment) {
    await page.getByRole("button", { name: "Upload references", exact: true }).click();
    await page.getByLabel("Object name", { exact: true }).fill(name);
    await page
      .locator("input[type=file]")
      .setInputFiles(files.map((file) => path.join(output, "references", file)));
    await page.getByRole("button", { name: "Save to library" }).click();
    await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  }
  await page.getByRole("button", { name: "Missions", exact: true }).click();
  await page.getByRole("button", { name: "Station search", exact: true }).click();
  if (await page.getByRole("button", { name: "Dismiss notification", exact: true }).count())
    await page.getByRole("button", { name: "Dismiss notification", exact: true }).click();
  const objects = await (await page.request.get(base + "/api/objects")).json();
  await page
    .getByRole("combobox", { name: "Search target" })
    .selectOption(objects.find((o) => o.name === "secret_box_1").id);
  await expect(page.getByRole("button", { name: "Start station search" })).toBeEnabled({
    timeout: 15000,
  });
  const observer = action === "sign-out" || expiryAction
    ? await browser.newPage({ viewport }) : null;
  if (authorCookie) {
    // The first real worker job loads its navigation and vision dependencies.
    const leadMs = action === "expire-author" ? 17000 : 3800;
    const delayMs = authorCookie.expires * 1000 - Date.now() - leadMs;
    if (delayMs < 0) throw new Error("Author pairing expired too soon to stage the charter.");
    await new Promise(resolve => setTimeout(resolve, delayMs));
  }
  if (observer) {
    observer.on("pageerror", error => errors.push(error.message));
    await pair(observer);
    if (action === "sign-out")
      await observer.getByRole("button", { name: "Console settings", exact: true }).click();
  }
  await page.getByRole("button", { name: "Start station search" }).click();
  await expect(page.getByRole("combobox", { name: "Search run" })).toBeVisible();
  await page.screenshot({ path: path.join(output, "desktop-started.png"), fullPage: true });
  if (expiryAction) {
    const after = await observeAuthorExpiry(page, observer, authorCookie, action === "expire-author");
    page = observer;
    await page.getByRole("button", { name: "Missions", exact: true }).click();
    await page.getByRole("button", { name: "Station search", exact: true }).click();
    await observeStoppedCamera(after);
  } else if (action) {
    let moving = await waitForMotion();
    let observerSignOut;
    let sentAt;
    if (observer) {
      const active = await (await page.request.get(base + "/api/search")).json();
      await signOut(observer);
      const after = await waitForMotion(moving);
      const stillActive = await (await page.request.get(base + "/api/search")).json();
      expect(stillActive.runs[0]).toMatchObject({ id: active.runs[0].id, status: "running" });
      observerSignOut = { run: active.runs[0].id, before: moving.camera.frame_id,
        after: after.camera.frame_id, command: after.control.command };
      await pair(observer);
      await page.getByRole("button", { name: "Console settings", exact: true }).click();
      moving = await waitForMotion();
      sentAt = Date.now();
      await signOut(page);
      page = observer;
    } else {
      sentAt = Date.now();
      await page
        .getByRole("button", { name: action === "cancel" ? "Cancel and stop" : "STOP", exact: true })
        .click();
    }
    await expect.poll(async () => {
      const { control } = await controlSample();
      return !control.armed && control.stop_acknowledged &&
        control.last_ack_at !== moving.control.last_ack_at && !hasMotion(control.command);
    }).toBe(true);
    const after = await controlSample();
    await fs.writeFile(
      path.join(output, "stop-action.json"),
      JSON.stringify({ action, sentAt, observedStoppedAt: Date.now(), observerSignOut, after }, null, 2),
    );
    if (observer) {
      expect(after.control.reason).toBe("operator_signed_out");
      await page.getByRole("button", { name: "Missions", exact: true }).click();
      await page.getByRole("button", { name: "Station search", exact: true }).click();
    }
    await observeStoppedCamera(after);
  }
  let overview;
  const deadline = Date.now() + 900000;
  while (Date.now() < deadline) {
    overview = await (await page.request.get(base + "/api/search")).json();
    if (overview.runs.length && !["queued", "running"].includes(overview.runs[0].status)) break;
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
  if (!overview?.runs.length || ["queued", "running"].includes(overview.runs[0].status))
    throw new Error("Search did not terminate within the evaluation budget.");
  const exported = await page.request.get(base + `/api/search/${overview.runs[0].id}?export=true`);
  if (!exported.ok()) throw new Error("Complete run evidence export failed.");
  overview.runs[0] = await exported.json();
  if (action === "sign-out")
    expect(overview.runs[0]).toMatchObject({
      status: "cancelled", error: { code: "SEARCH_CANCELLED", message: "operator_signed_out" },
    });
  const expiryAlert = page.getByRole("alert").filter({ hasText: "SEARCH_OWNER_SESSION_ENDED" });
  if (expiryAction) await expect(expiryAlert).toBeVisible({ timeout: 10000 });
  await page.waitForTimeout(1700);
  await page.screenshot({ path: path.join(output, "desktop-result.png"), fullPage: true });
  await page.setViewportSize({ width: 844, height: 390 });
  await page.screenshot({ path: path.join(output, "phone-landscape-result.png"), fullPage: true });
  const evidenceAnchor = expiryAction ? expiryAlert
    : page.getByRole("heading", { name: "Search evidence", exact: true });
  await evidenceAnchor.scrollIntoViewIfNeeded();
  await page.screenshot({ path: path.join(output, "phone-landscape-evidence.png") });
  await page.setViewportSize({ width: 390, height: 844 });
  if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth))
    throw new Error("Phone search viewport has page overflow.");
  await page.screenshot({ path: path.join(output, "phone-result.png"), fullPage: true });
  if (overview.sightings.length && overview.runs[0].status === "completed") {
    const target = objects.find((o) => o.name === "secret_box_1");
    const history = await (
      await page.request.get(base + `/api/objects/${target.id}/history`)
    ).json();
    if (!history.automatic_sightings.some((s) => s.search_id === overview.runs[0].id))
      throw new Error("Confirmed model sighting missing from Library history.");
    await page.reload();
    await page.getByRole("button", { name: "Memory", exact: true }).click();
    await page.locator(".object-card").filter({ hasText: "secret_box_1" }).click();
    await expect(
      page.getByRole("heading", { name: "Automatic model sightings", exact: true }),
    ).toBeVisible();
    await page.screenshot({
      path: path.join(output, "phone-automatic-history.png"),
      fullPage: true,
    });
    await fs.writeFile(path.join(output, "library-history.json"), JSON.stringify(history, null, 2));
    const room = await (await page.request.get(base + "/api/room")).json();
    if (
      !room.timeline.some((row) => row.source === "model_inference" && row.object_id === target.id)
    )
      throw new Error("Model observation missing from shared Room timeline.");
    const questionResponse = await page.request.post(base + "/api/room/queries", {
      data: { kind: "last_seen", object_id: target.id },
    });
    if (!questionResponse.ok()) throw new Error("Historical question failed.");
    const answer = await questionResponse.json();
    if (
      answer.status !== "supported" ||
      !answer.evidence.some((row) => row.source === "model_inference")
    )
      throw new Error("Historical answer did not use actual model evidence.");
    await fs.writeFile(
      path.join(output, "room-model-answer.json"),
      JSON.stringify({ room, answer }, null, 2),
    );
  }
  await fs.writeFile(
    path.join(output, "app-result.json"),
    JSON.stringify({ overview, browserErrors: errors }, null, 2),
  );
  if (errors.length) throw new Error(errors.join("\n"));
  console.log(
    JSON.stringify({
      status: overview.runs[0].status,
      result: overview.runs[0].result,
      error: overview.runs[0].error,
    }),
  );
} catch (error) {
  await page.screenshot({ path: path.join(output, "browser-failure.png") }).catch(() => {});
  await fs.writeFile(path.join(output, "browser-failure.txt"), String(error) + "\n");
  throw error;
} finally {
  await browser.close();
}
