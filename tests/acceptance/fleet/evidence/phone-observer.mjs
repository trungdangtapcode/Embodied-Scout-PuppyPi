import { writeFile } from "node:fs/promises";
import { setTimeout as delay } from "node:timers/promises";
import { chromium, expect, artifacts, button, operatorUrl } from "../support/browser.mjs";
import { absent, captureClip, digest, json, launchPublisher, openConsole, openRobot, photo, producer,
  robotApi, screen } from "./phone-observer-browser.mjs";

const report = { stages: [], media: "Native Charlie Gazebo clip supplied as a Chromium virtual camera" };
const save = () => writeFile(artifacts + "/phone-observer.json", JSON.stringify(report, null, 2) + "\n");
const stage = async (name, detail) => { report.stages.push({ name, ...detail }); await save(); };
const alpha = robotApi("alpha");
const observerJpeg = new RegExp(alpha + "/observer/[^/]+/frames/[0-9]+$");

async function displayedAge(page) {
  return page.locator(".phone-observer").evaluate(panel => {
    const image = panel.querySelector(".observer-preview img:not([hidden])");
    const clock = panel.textContent.match(/(?:Arrival age:|Displayed frame age ≤)\s*(\d+) ms/);
    return {
      url: image?.currentSrc || null,
      loaded: !!(image?.complete && image.naturalWidth > 0),
      ageMs: clock ? Number(clock[1]) : null,
      sampledAt: performance.now(),
    };
  });
}

async function holdStart(page, url) {
  const accepted = Promise.withResolvers();
  const gate = Promise.withResolvers();
  const finished = Promise.withResolvers();
  let claimed = false;
  const handler = async route => {
    if (route.request().method() !== "POST" || claimed) return route.continue();
    claimed = true;
    let response;
    try {
      response = await route.fetch({ timeout: 5000 });
      const body = await response.json();
      accepted.resolve({ status: response.status(), session: body.session });
      await gate.promise;
      await route.fulfill({ response });
      finished.resolve("response released");
    } catch (error) {
      accepted.resolve({ error: String(error) });
      finished.resolve("browser cancelled delivery");
    } finally {
      await response?.dispose().catch(() => {});
    }
  };
  await page.route(url, handler);
  return {
    async accepted() {
      return Promise.race([accepted.promise, delay(6000).then(() => ({ error: "No observer start response" }))]);
    },
    async release() {
      gate.resolve();
      const result = await finished.promise;
      await page.unroute(url, handler);
      return result;
    },
    unblock: gate.resolve,
  };
}

async function holdFrame(page) {
  const { promise: data, resolve: capture } = Promise.withResolvers();
  const { promise: gate, resolve: release } = Promise.withResolvers();
  const { promise: complete, resolve: finished } = Promise.withResolvers();
  let captured = false;
  await page.route(observerJpeg, async route => {
    const began = performance.now();
    try {
      const response = await route.fetch();
      if (!response.ok()) {
        await route.fulfill({ response });
        return;
      }
      if (captured) {
        await route.fulfill({ response });
        return;
      }
      captured = true;
      capture({ url: response.url(), sha256: digest(await response.body()), began,
        hostReceiptAgeMs: response.headers()["x-host-receipt-age-ms"] });
      await gate;
      try {
        await route.fulfill({ response });
        finished("released");
      } catch (error) {
        finished(String(error));
      }
    } catch (error) {
      if (captured) finished(String(error));
      else capture({ error: String(error) });
    }
  });
  return {
    async get() {
      const frame = await Promise.race([data, delay(5000).then(() => ({ error: "No successful observer JPEG" }))]);
      if (frame.error) throw Error(frame.error);
      return frame;
    },
    async release() {
      release();
      const outcome = await complete;
      await page.unroute(observerJpeg);
      return outcome;
    },
    unblock: release,
  };
}

async function holdFrameRequest(page) {
  const { promise: gate, resolve: resume } = Promise.withResolvers();
  const { promise: completed, resolve: finish } = Promise.withResolvers();
  let request;
  await page.route(observerJpeg, async route => {
    const parts = new URL(route.request().url()).pathname.split("/");
    request = { url: route.request().url(), sequence: Number(parts.at(-1)), session: parts.at(-3) };
    await gate;
    let response;
    try {
      response = await route.fetch({ timeout: 1200 });
      const status = response.status();
      const body = response.ok() ? null : await response.json();
      await route.fulfill({ response });
      finish({ status, errorCode: body?.error?.code });
    } catch (error) {
      finish({ error: String(error) });
    } finally {
      await response?.dispose().catch(() => {});
    }
  }, { times: 1 });
  return {
    async request() {
      await expect.poll(() => request, { intervals: [25, 50, 100] }).toBeDefined();
      return request;
    },
    async release() {
      resume();
      return completed;
    },
  };
}

async function recordVisibleFrames(page) {
  await page.locator(".observer-preview").evaluate(preview => {
    const updates = [];
    const sample = () => {
      const image = preview.querySelector("img:not([hidden])");
      const url = image?.currentSrc || null;
      const loaded = !!(image?.complete && image.naturalWidth > 0);
      const last = updates.at(-1);
      if (!last || last.url !== url || last.loaded !== loaded)
        updates.push({ url, loaded, at: performance.now() });
    };
    const observer = new MutationObserver(sample);
    observer.observe(preview, { childList: true, subtree: true, attributes: true });
    sample();
    window.finishObserverPreviewRecord = () => {
      observer.disconnect();
      return updates;
    };
  });
}

async function holdStatus(page) {
  const url = alpha + "/observer";
  const { promise: gate, resolve: unblock } = Promise.withResolvers();
  const responses = [];
  const deliveries = [];
  const forward = async route => {
    let response;
    try {
      response = await route.fetch();
      responses.push({ status: response.status(), ...(await response.json()).session });
      await gate;
      const failure = route.request().failure();
      if (failure) return { cancelled: failure.errorText };
      await route.fulfill({ response });
      return { delivered: true };
    } catch (error) {
      const failure = route.request().failure();
      if (failure) return { cancelled: failure.errorText };
      // Playwright may retire the route before reporting the request failure.
      if (String(error).includes("Route is already handled!")) return { cancelled: String(error) };
      return { error: String(error) };
    } finally {
      await response?.dispose().catch(() => {});
    }
  };
  const handler = route => {
    const delivery = forward(route);
    deliveries.push(delivery);
    return delivery;
  };
  await page.route(url, handler);
  return {
    responses,
    async release() {
      const withheld = [...deliveries];
      unblock();
      const outcomes = await Promise.all(withheld);
      await page.unroute(url, handler);
      return outcomes;
    },
    unblock,
  };
}

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const viewer = await browser.newPage({ viewport: screen });
let camera;
let sender;
let held;
let heldStatus;
let heldStart;
let step = "pair the viewer with Alpha";
try {
  await openConsole(viewer, "alpha");
  await expect(absent(viewer)).toBeVisible();
  const peers = Object.fromEntries(await Promise.all(["alpha", "bravo", "charlie"].map(async id =>
    [id, await json(viewer, robotApi(id) + "/state")])));
  const { clip, frames } = await captureClip(viewer);
  await stage("Capture native Charlie input for the browser virtual camera", { frames });
  camera = await launchPublisher(clip);
  sender = await camera.newPage({ viewport: screen, permissions: ["camera"] });
  await sender.addInitScript(() => {
    const send = window.fetch.bind(window);
    window.observerUploadDigests = {};
    window.fetch = (input, options) => {
      const response = send(input, options);
      if (options?.method === "PUT" && options.body instanceof Blob) {
        const path = new URL(String(input), location.href).pathname;
        if (path.includes("/observer/")) {
          void options.body.arrayBuffer().then(bytes => crypto.subtle.digest("SHA-256", bytes)).then(hash => {
            window.observerUploadDigests[path] = Array.from(new Uint8Array(hash), byte =>
              byte.toString(16).padStart(2, "0")).join("");
          });
        }
      }
      return response;
    };
  });
  await openConsole(sender, "alpha");

  step = "expire an actual start request after the host reserves the observer";
  heldStart = await holdStart(sender, alpha + "/observer");
  await producer(sender).click();
  const pendingStart = await heldStart.accepted();
  expect(pendingStart.error).toBeUndefined();
  expect(pendingStart.status).toBe(201);
  const stalledId = pendingStart.session.id;
  const reserved = await json(viewer, alpha + "/observer");
  expect(reserved.session.id).toBe(stalledId);
  expect(reserved.session.sequence).toBe(-1);
  expect(reserved.available).toBe(false);
  const localPreview = sender.getByLabel("Local phone camera preview");
  await localPreview.evaluate(video => { window.observerStartupTracks = video.srcObject.getTracks(); });
  const startup = {
    reserved: reserved.session,
    before: await localPreview.evaluate(() => window.observerStartupTracks.map(track => track.readyState)),
  };
  const startError = sender.getByRole("alert").filter({ hasText: "Phone camera session start timed out." });
  try {
    await expect(startError).toBeVisible({ timeout: 4500 });
    await expect(producer(sender)).toBeEnabled();
  } finally {
    startup.after = await localPreview.evaluate(() => window.observerStartupTracks.map(track => track.readyState));
    startup.timeoutVisible = await startError.isVisible();
    await stage(step, startup);
  }
  expect(startup.before).toContain("live");
  expect(startup.after).toEqual(startup.before.map(() => "ended"));
  startup.delivery = await heldStart.release();
  heldStart = null;
  await expect(absent(viewer)).toBeVisible();
  await expect(photo(viewer)).toHaveCount(0);
  await expect.poll(async () => {
    const status = await json(viewer, alpha + "/observer");
    return !status.session || (status.session.id === stalledId && status.session.sequence === -1
      && !status.available && status.receipt_age_s >= 5);
  }).toBe(true);
  expect(await sender.evaluate(() => Object.keys(window.observerUploadDigests))).toEqual([]);
  await save();

  step = "share Charlie's prerecorded input through Alpha's actual phone-camera UI";
  held = await holdFrame(viewer);
  await producer(sender).click();
  const delivered = await held.get();
  await expect.poll(() => sender.evaluate(path => window.observerUploadDigests[path],
    new URL(delivered.url).pathname)).toBe(delivered.sha256);
  expect(await held.release()).toBe("released");
  held = null;
  await expect.poll(() => photo(viewer).evaluate(img => img.complete && img.naturalWidth > 0)).toBe(true);
  const first = await json(viewer, alpha + "/observer");
  expect(first.available).toBe(true);
  expect(first.session.id).not.toBe(stalledId);
  expect(first.capture_clock).toBe("phone_wall_clock");
  expect(first.source_age_s).toBeNull();
  expect(first.calibration_revision).toBeNull();
  await viewer.screenshot({ path: artifacts + "/observer-active.png" });
  await stage(step, { observer: first.session, matched_jpeg_sha256: delivered.sha256 });

  step = "measure the visible image age while the next JPEG is in flight";
  held = await holdFrame(viewer);
  const delayed = await held.get();
  const beforeHold = await displayedAge(viewer);
  await delay(1050);
  const duringHold = await displayedAge(viewer);
  const currentPublisher = await json(sender, alpha + "/observer");
  const replacement = await held.release();
  held = null;
  const expectedElapsed = duringHold.sampledAt - beforeHold.sampledAt;
  await stage(step, { before: beforeHold, during: duringHold, expected_elapsed_ms: expectedElapsed,
    publisher: currentPublisher.session, delayed_url: delayed.url, replacement,
    delayed_receipt_age_ms: delayed.hostReceiptAgeMs });
  expect(duringHold.loaded).toBe(true);
  expect(duringHold.url).toBe(beforeHold.url);
  expect(currentPublisher.session.sequence).toBeGreaterThan(Number(delayed.url.split("/").at(-1)));
  expect(beforeHold.ageMs).not.toBeNull();
  expect(duringHold.ageMs).not.toBeNull();
  expect(Math.abs(duringHold.ageMs - beforeHold.ageMs - expectedElapsed)).toBeLessThan(300);
  expect(Number(delayed.hostReceiptAgeMs)).toBeGreaterThanOrEqual(0);
  expect(replacement).toBe("released");
  await expect.poll(async () => {
    const next = await displayedAge(viewer);
    return next.loaded && next.url !== beforeHold.url && next.ageMs !== null;
  }).toBe(true);
  await stage("paint a replacement with its own receipt age", await displayedAge(viewer));

  step = "recover from a real mailbox replacement without blanking the visible image";
  await recordVisibleFrames(viewer);
  const frameRequest = await holdFrameRequest(viewer);
  try {
    const requested = await frameRequest.request();
    let publisher;
    await expect.poll(async () => {
      publisher = (await json(sender, alpha + "/observer")).session;
      return publisher?.sequence;
    }, { timeout: 1200, intervals: [30, 60, 100] }).toBeGreaterThan(requested.sequence);
    expect(publisher.id).toBe(requested.session);
    const displayed = await displayedAge(viewer);
    const [forwarded, browserResponse] = await Promise.all([
      frameRequest.release(),
      viewer.waitForResponse(response => response.url() === requested.url, { timeout: 3000 }),
    ]);
    expect(browserResponse.status()).toBe(404);
    expect(forwarded).toEqual({ status: 404, errorCode: "OBSERVER_FRAME_NOT_FOUND" });
    await expect.poll(async () => {
      const next = await displayedAge(viewer);
      return next.loaded && next.url !== displayed.url && next.ageMs !== null;
    }).toBe(true);
    const visible = await viewer.evaluate(() => window.finishObserverPreviewRecord());
    await stage(step, { requested, publisher, browser_status: browserResponse.status(), raw: forwarded,
      before: displayed, recovered: await displayedAge(viewer), visible });
    expect(visible.length).toBeGreaterThan(1);
    expect(visible.every(frame => frame.loaded && frame.url)).toBe(true);
  } finally {
    void frameRequest.release();
  }

  step = "stop sharing before an older successful JPEG reaches the viewer";
  held = await holdFrame(viewer);
  const old = await held.get();
  await button(sender, "Stop sharing").click();
  await expect(absent(viewer)).toBeVisible();
  await expect(photo(viewer)).toHaveCount(0);
  await viewer.evaluate(() => {
    const preview = document.querySelector(".observer-preview");
    window.lateObserverImages = [];
    new MutationObserver(() => {
      const image = preview.querySelector("img");
      if (image) window.lateObserverImages.push({ loaded: image.complete });
    }).observe(preview, { childList: true, subtree: true, attributes: true });
  });
  const heldMs = performance.now() - old.began;
  expect(heldMs).toBeLessThan(1500);
  const release = await held.release();
  held = null;
  await delay(500);
  const lateImages = await viewer.evaluate(() => window.lateObserverImages);
  await stage(step, { old_url: old.url, sha256: old.sha256, held_ms: heldMs, release, lateImages });
  expect(lateImages).toEqual([]);

  step = "lose the viewer status path while the same publisher continues sharing";
  await producer(sender).click();
  await expect.poll(() => photo(viewer).evaluate(img => img.complete && img.naturalWidth > 0)).toBe(true);
  const second = await json(viewer, alpha + "/observer");
  expect(second.session.id).not.toBe(first.session.id);
  const viewerDocument = await viewer.evaluate(() => performance.timeOrigin);
  heldStatus = await holdStatus(viewer);
  await expect.poll(() => heldStatus.responses[0]?.id).toBe(second.session.id);
  // Keep the fault in place beyond one deadline and into the retry window.
  const holdConfirmed = performance.now();
  await delay(2100);
  const during = await json(sender, alpha + "/observer");
  const display = await viewer.locator(".phone-observer").evaluate(panel => ({
    badge: panel.querySelector(".badge").textContent.trim(),
    hasImage: !!panel.querySelector(".observer-preview img"),
  }));
  await viewer.screenshot({ path: artifacts + "/observer-status-outage.png" });
  await stage(step, { held_ms: performance.now() - holdConfirmed, display,
    initial_sequence: second.session.sequence, publisher: during.session, withheld: heldStatus.responses });
  expect(during.session.id).toBe(second.session.id);
  expect(during.session.sequence).toBeGreaterThan(second.session.sequence);
  expect(display).toEqual({ badge: "Camera status unavailable", hasImage: false });
  expect(heldStatus.responses.length).toBeGreaterThan(1);

  step = "restore the viewer status path without reloading or restarting the publisher";
  const deliveries = await heldStatus.release();
  heldStatus = null;
  await expect(viewer.getByText("External camera online", { exact: true })).toBeVisible();
  await expect.poll(() => photo(viewer).evaluate(img => img.complete && img.naturalWidth > 0)).toBe(true);
  const restored = await json(viewer, alpha + "/observer");
  expect(restored.session.id).toBe(second.session.id);
  expect(restored.session.sequence).toBeGreaterThanOrEqual(during.session.sequence);
  const sameDocument = await viewer.evaluate(origin => performance.timeOrigin === origin, viewerDocument);
  await viewer.screenshot({ path: artifacts + "/observer-status-restored.png" });
  await stage(step, { session: restored.session, deliveries, sameDocument });
  expect(sameDocument).toBe(true);
  expect(deliveries).toContainEqual(expect.objectContaining({ cancelled: expect.any(String) }));
  expect(deliveries).toContainEqual({ delivered: true });
  expect(deliveries.filter(delivery => delivery.error)).toEqual([]);

  step = "switch the publisher to Bravo";
  await openRobot(sender, "bravo");
  await expect(absent(sender)).toBeVisible();
  await expect.poll(() => json(viewer, alpha + "/observer")).toEqual({ session: null });
  const inaccessible = await viewer.request.get(
    alpha + `/observer/${second.session.id}/frames/${second.session.sequence}`);
  expect(inaccessible.status()).toBe(404);
  await inaccessible.dispose();
  for (const id of ["alpha", "bravo", "charlie"]) {
    const state = await json(viewer, robotApi(id) + "/state");
    expect(state.camera.provenance.session_id).toBe(peers[id].camera.provenance.session_id);
    expect(state.camera.frame_id).not.toBe(peers[id].camera.frame_id);
    expect(state.control.armed).toBe(false);
    expect(await json(viewer, robotApi(id) + "/observer")).toEqual({ session: null });
  }
  await viewer.screenshot({ path: artifacts + "/observer-after-switch.png" });
  await stage(step, { new_session: second.session.id, old_frame_status: 404 });

  step = "sign out the publisher while Alpha is still receiving images";
  const viewerBeforeSignOut = await viewer.evaluate(() => performance.timeOrigin);
  await openRobot(sender, "alpha");
  await producer(sender).click();
  await expect.poll(() => photo(viewer).evaluate(img => img.complete && img.naturalWidth > 0)).toBe(true);
  await sender.getByLabel("Local phone camera preview").evaluate(video => {
    window.signedOutTracks = video.srcObject.getTracks();
  });
  await button(sender, "Console settings").click();
  const beforeSignOut = await json(viewer, alpha + "/observer");
  expect(beforeSignOut.available).toBe(true);
  const signedOut = sender.waitForResponse(response =>
    response.url() === operatorUrl + "/api/session" && response.request().method() === "DELETE");
  await button(sender.getByRole("dialog", { name: "Console settings" }), "Sign out this device").click();
  const logout = await signedOut;
  const acknowledged = performance.now();
  const priorFrame = beforeSignOut.session;
  const oldJpeg = await viewer.request.get(alpha + `/observer/${priorFrame.id}/frames/${priorFrame.sequence}`);
  const oldStatus = oldJpeg.status();
  await oldJpeg.dispose();
  const afterSignOut = await json(viewer, alpha + "/observer");
  const elapsedMs = performance.now() - acknowledged;
  await stage(step, { logout: logout.status(), before: beforeSignOut, after: afterSignOut,
    viewerFrame: await displayedAge(viewer), old_frame_status: oldStatus, observed_ms_after_logout: elapsedMs });
  await viewer.screenshot({ path: artifacts + "/observer-publisher-signed-out.png" });
  expect(logout.status()).toBe(200);
  expect(elapsedMs).toBeLessThan(3000);
  expect(afterSignOut).toEqual({ session: null });
  expect(oldStatus).toBe(404);
  await expect(absent(viewer)).toBeVisible();
  await expect(photo(viewer)).toHaveCount(0);
  const viewerClearedMs = performance.now() - acknowledged;
  await expect(sender.getByLabel("Pairing code")).toBeVisible();
  const localTrackStates = () => sender.evaluate(() => window.signedOutTracks.map(track => track.readyState));
  await expect.poll(localTrackStates).toEqual(["ended"]);
  Object.assign(report.stages.at(-1), { viewer_cleared_ms: viewerClearedMs, local_tracks: await localTrackStates() });
  await viewer.screenshot({ path: artifacts + "/observer-viewer-cleared-after-sign-out.png" });
  await save();

  step = "pair and explicitly share again after the publisher signs out";
  await openConsole(sender, "alpha");
  held = await holdFrame(viewer);
  await producer(sender).click();
  const restoredFrame = await held.get();
  const restoredPath = new URL(restoredFrame.url).pathname;
  const restoredId = restoredPath.split("/").at(-3);
  expect(restoredId).not.toBe(beforeSignOut.session.id);
  await expect.poll(() => sender.evaluate(path => window.observerUploadDigests[path], restoredPath))
    .toBe(restoredFrame.sha256);
  expect(await held.release()).toBe("released");
  held = null;
  await expect.poll(() => photo(viewer).evaluate(img => img.complete && img.naturalWidth > 0)).toBe(true);
  const resumed = await json(viewer, alpha + "/observer");
  expect(resumed.session.id).toBe(restoredId);
  const viewerStayedOpen = await viewer.evaluate(origin => performance.timeOrigin === origin, viewerBeforeSignOut);
  expect(viewerStayedOpen).toBe(true);
  await button(sender, "Stop sharing").click();
  await expect(absent(viewer)).toBeVisible();
  await stage(step, { session: resumed.session.id, matched_jpeg_sha256: restoredFrame.sha256, viewerStayedOpen });
} catch (error) {
  report.failure = { step, message: String(error) };
  await viewer.screenshot({ path: artifacts + "/observer-failure.png" }).catch(() => {});
  await sender?.screenshot({ path: artifacts + "/observer-sender-failure.png" }).catch(() => {});
  throw error;
} finally {
  held?.unblock();
  heldStatus?.unblock();
  heldStart?.unblock();
  await save();
  if (camera) await camera.close();
  await browser.close();
}
