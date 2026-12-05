import { join } from "node:path";
import { setTimeout as wait } from "node:timers/promises";
import { artifacts, button, chromium, expect, operatorUrl, request } from "../support/browser.mjs";
import { writeFleetReport } from "../support/report.mjs";
import { absent, captureClip, json, launchPublisher, openConsole, photo, producer, robotApi, screen }
  from "./phone-observer-browser.mjs";

const alpha = robotApi("alpha");
const sessionUrl = `${operatorUrl}/api/session`;
const report = { stages: [], media: "Native Charlie Gazebo clip supplied as a Chromium virtual camera" };
const save = () => writeFleetReport(join(artifacts, "phone-observer-expiry.json"), report);
const stage = async (name, detail) => {
  report.stages.push({ name, ...detail });
  await save();
};
const browser = await chromium.launch({ args: ["--disable-gpu"] });
let camera, sender, viewer, originalSession;
let step = "prepare the original simulated camera clip";
const hasDecodedImage = page => photo(page).evaluate(img => img.complete && img.naturalWidth > 0);

async function status(client, url) {
  const reply = await client.get(url);
  try {
    return reply.status();
  } finally {
    await reply.dispose();
  }
}

try {
  const recorder = await browser.newPage({ viewport: screen });
  await openConsole(recorder, "charlie");
  const { clip, frames } = await captureClip(recorder);
  await recorder.close();
  await stage(step, { frames });

  step = "start a share under the configured 24-second pairing lifetime";
  camera = await launchPublisher(clip);
  sender = await camera.newPage({ viewport: screen, permissions: ["camera"] });
  const pairing = await openConsole(sender, "alpha");
  expect(pairing.maxAge).toBe(24);
  const token = (await sender.context().cookies(operatorUrl)).find(cookie => cookie.name === "puppypi_session");
  expect(token?.value).toBeTruthy();
  // Keep a separate HTTP context with the real original cookie so a browser
  // dropping an expired cookie cannot account for the server's 401.
  originalSession = await request.newContext({ extraHTTPHeaders: { Cookie: `${token.name}=${token.value}` } });
  await producer(sender).click();
  await expect.poll(async () => (await json(sender, alpha + "/observer")).available).toBe(true);
  await sender.getByLabel("Local phone camera preview").evaluate(video => {
    window.expiringVideoTracks = video.srcObject.getTracks();
  });
  const localTracks = () => sender.evaluate(() => window.expiringVideoTracks.map(track => track.readyState));
  expect(await localTracks()).toEqual(["live"]);
  const first = await json(sender, alpha + "/observer");
  await stage(step, { pairing, publisher: first.session });

  step = "pair the independent viewer late and observe the same live publisher";
  const expectedExpiry = pairing.acknowledgedAt + pairing.maxAge * 1000;
  await wait(Math.max(0, expectedExpiry - 6000 - performance.now()));
  viewer = await browser.newPage({ viewport: screen });
  const viewing = await openConsole(viewer, "alpha");
  expect(viewing.maxAge).toBe(pairing.maxAge);
  const viewerDocument = await viewer.evaluate(() => performance.timeOrigin);
  await expect.poll(() => hasDecodedImage(viewer)).toBe(true);
  const nativeBefore = await json(viewer, alpha + "/state");
  const earlier = await json(viewer, alpha + "/observer");
  expect(earlier.session.id).toBe(first.session.id);
  expect(earlier.session.sequence).toBeGreaterThan(first.session.sequence);
  await stage(step, { viewerPairedMsAfterSender: viewing.acknowledgedAt - pairing.acknowledgedAt,
    session: earlier.session.id, sequence: earlier.session.sequence });

  step = "observe server expiry without a Stop or Sign out action";
  let expiredAt;
  let lastLive = { observedAt: performance.now(), value: earlier };
  await expect.poll(async () => {
    const code = await status(originalSession, sessionUrl);
    if (code === 401) expiredAt = performance.now();
    else if (code === 200) {
      const value = await json(viewer, alpha + "/observer");
      if (value.available && value.session.id === first.session.id) lastLive = { observedAt: performance.now(), value };
    }
    return code;
  }, { intervals: [65, 85, 100], timeout: 8500 }).toBe(401);
  const last = lastLive.value.session;
  const oldFrameStatus = await status(viewer.request, `${alpha}/observer/${last.id}/frames/${last.sequence}`);
  const cleared = await json(viewer, alpha + "/observer");
  const verifiedAt = performance.now();
  const oldScopedStatus = await status(originalSession, alpha + "/observer");
  const viewerStatus = await status(viewer.request, sessionUrl);
  await stage(step, { original: 401, oldScopedStatus, oldFrameStatus, cleared, viewerStatus,
    lastLive: lastLive.value, lastLiveMsBeforeExpiryObserved: expiredAt - lastLive.observedAt,
    expiryObservedMsAfterPair: expiredAt - pairing.submittedAt, verifiedMsAfterExpiryObserved: verifiedAt - expiredAt });
  expect(lastLive.value.receipt_age_s * 1000 + verifiedAt - lastLive.observedAt).toBeLessThan(2000);
  expect(last.sequence).toBeGreaterThan(earlier.session.sequence);
  expect(oldScopedStatus).toBe(401);
  expect(viewerStatus).toBe(200);
  expect(oldFrameStatus).toBe(404);
  expect(cleared).toEqual({ session: null });

  step = "verify the publisher releases its camera and the viewer clears only the external image";
  await expect(absent(viewer)).toBeVisible();
  await expect(photo(viewer)).toHaveCount(0);
  const viewerClearedAt = performance.now();
  await expect(sender.getByLabel("Pairing code")).toBeVisible();
  await expect.poll(localTracks).toEqual(["ended"]);
  const nativeAfter = await json(viewer, alpha + "/state");
  expect(nativeAfter.camera.provenance.session_id).toBe(nativeBefore.camera.provenance.session_id);
  expect(nativeAfter.camera.frame_id).not.toBe(nativeBefore.camera.frame_id);
  expect(nativeAfter.control.armed).toBe(false);
  await viewer.screenshot({ path: join(artifacts, "observer-viewer-after-expiry.png") });
  await stage(step, { viewerClearedMsAfterExpiryObserved: viewerClearedAt - expiredAt,
    localTracks: await localTracks(), nativeBefore: nativeBefore.camera.frame_id, nativeAfter: nativeAfter.camera.frame_id });

  step = "re-pair the sender and explicitly publish to the same viewer";
  await openConsole(sender, "alpha");
  const frameReply = viewer.waitForResponse(response =>
    response.url().startsWith(alpha + "/observer/") && /\/frames\/\d+$/.test(response.url()) && response.ok());
  await producer(sender).click();
  const fresh = await frameReply;
  const source = new URL(fresh.url()).pathname.split("/").at(-3);
  expect(source).not.toBe(first.session.id);
  await expect.poll(() => hasDecodedImage(viewer)).toBe(true);
  expect((await json(viewer, alpha + "/observer")).session.id).toBe(source);
  const viewerStayedOpen = await viewer.evaluate(origin => performance.timeOrigin === origin, viewerDocument);
  expect(viewerStayedOpen).toBe(true);
  await stage(step, { source, viewerStayedOpen });
  await button(sender, "Stop sharing").click();
  await expect(absent(viewer)).toBeVisible();
} catch (error) {
  report.failure = { step, message: String(error) };
  await viewer?.screenshot({ path: join(artifacts, "observer-expiry-failure.png") }).catch(() => {});
  await sender?.screenshot({ path: join(artifacts, "observer-expiry-sender-failure.png") }).catch(() => {});
  throw error;
} finally {
  await save();
  await originalSession?.dispose();
  await camera?.close();
  await browser.close();
}
