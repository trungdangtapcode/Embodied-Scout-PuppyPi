import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { once } from "node:events";
import { access, open, readFile, writeFile } from "node:fs/promises";
import { chromium, expect, adminUrl, artifacts, button, credential, env, operatorUrl, sourceImagePoints } from "../support/browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const viewport = { width: 1190, height: 680 };
const operator = await browser.newPage({ viewport });
const admin = await browser.newPage({ viewport });
await operator.addInitScript(() => {
  window.trackingPaint = null;
  addEventListener("puppypi-tracking-painted", event => {
    if (event.detail.observation_state !== "initialization_only") window.trackingPaint = event.detail;
  });
});
const names = { alpha: "PuppyPi Alpha", bravo: "PuppyPi Bravo" };
const modulesPath = target => `${adminUrl}/api/fleet/robots/${target}/modules`;
const robotPath = target => `${operatorUrl}/api/robots/${target}`;
const rowNamed = name => admin.locator(".module-row").filter({ hasText: name });
const trackingRow = rowNamed("Interactive tracking");
const trackingState = trackingRow.locator(".module-runtime");
const pin = button(operator, "Select target");
const approve = button(operator, "Track this object");
const stages = [];
const report = { stages };
const save = () => writeFile(`${artifacts}/tracking-results.json`, JSON.stringify(report, null, 2) + "\n");
const shot = (page, name) => page.screenshot({ path: `${artifacts}/tracking-${name}.png` });
const stage = async (action, data) => { stages.push({ action, ...data }); await save(); };
const terminal = ["failed", "interrupted", "stopped"];
const trackingThreads = Number(env.PUPPYPI_TRACKING_THREADS ?? 8);
const exited = pid => access(`/proc/${pid}`).then(() => false, () => true);

async function read(pending) {
  const response = await pending;
  try {
    expect(response.ok(), await response.text()).toBe(true);
    return await response.json();
  } finally {
    await response.dispose?.();
  }
}

const overview = target => read(operator.request.get(`${robotPath(target)}/tracking`));
const session = (target, id) => read(operator.request.get(`${robotPath(target)}/tracking/sessions/${id}`));
const robot = target => read(operator.request.get(`${robotPath(target)}/state`));
const camera = async target => (await robot(target)).camera.frame_id;
const scope = id => id.split(":")[0];
const managed = async (target, kind = "tracking") => (await read(admin.request.get(modulesPath(target))))
  .modules.find(item => item.id === kind);

async function openModules(target, row = trackingRow) {
  const article = admin.getByRole("article", { name: names[target], exact: true });
  const toggle = button(article, "Modules");
  if (await toggle.getAttribute("aria-expanded") !== "true") await toggle.click();
  const details = row.locator("details");
  if (await details.getAttribute("open") === null) await details.locator("summary").click();
}

async function requestAction(target, action, kind = "tracking", row = trackingRow) {
  const response = admin.waitForResponse(reply => reply.request().method() === "POST" &&
    reply.url() === `${modulesPath(target)}/${kind}/${action}`);
  await button(row, action === "start" ? "Start worker" : "Stop worker").click();
  return response;
}

async function ownedProcess(pid, module = "teach_and_find.tracking.worker", parent = env.SCOUT_TEST_REGISTRATION_PID) {
  const status = await readFile(`/proc/${pid}/status`, "utf8");
  expect(status.match(/^PPid:\s+(\d+)$/m)?.[1]).toBe(String(parent));
  const command = (await readFile(`/proc/${pid}/cmdline`, "utf8")).split("\0");
  expect(command[0]).toContain("/.venv-tracking/bin/python");
  expect(command).toContain(module);
}

async function start(target, parent) {
  await read(requestAction(target, "start"));
  await expect(trackingState).toHaveText("Ready", { timeout: 45000 });
  const { management } = await managed(target);
  await ownedProcess(management.pid, undefined, parent);
  expect(management.profile.device).toBe("cpu");
  expect(management.profile.profile_version).toBe(3);
  expect(management.profile.threads).toBe(trackingThreads);
  await expect.poll(async () => (await overview(target)).worker?.pid).toBe(management.pid);
  expect((await overview(target)).worker.alive).toBe(true);
  return management;
}

async function stop(target, pid) {
  await read(requestAction(target, "stop"));
  await expect(trackingState).toHaveText("Off");
  await expect.poll(() => exited(pid)).toBe(true);
  expect((await overview(target)).worker?.alive ?? false).toBe(false);
}

async function selectObservation(target) {
  await operator.getByRole("combobox", { name: "Select robot" }).selectOption(target);
  await operator.waitForURL(`${operatorUrl}/robots/${target}`);
  await button(operator, "Observe").click();
}

async function selectRobot(target) {
  await selectObservation(target);
  const tracking = operator.getByRole("region", { name: "Interactive target tracking" });
  const entry = button(operator, "Track target");
  await expect(tracking.or(entry).first()).toBeVisible();
  if (!(await tracking.isVisible())) await entry.click();
  await expect(tracking).toBeVisible();
}

async function registrationHandoff() {
  const row = rowNamed("Camera registration");
  const ready = row.locator(".module-runtime");
  const draftPath = robotPath("alpha") + "/enrollments";
  await openModules("alpha", row);
  await read(requestAction("alpha", "start", "enrollment", row));
  await expect(ready).toHaveText("Ready", { timeout: 45000 });
  const { management } = await managed("alpha", "enrollment");
  expect(management.profile.worker_protocol).toBe(2);
  await ownedProcess(management.pid, "teach_and_find.registration.worker");

  await openModules("bravo");
  const refused = await requestAction("bravo", "start");
  expect(refused.status()).toBe(409);
  expect(await refused.text()).toContain("alpha owns the fleet's CPU model slot (Registration)");
  expect((await managed("alpha", "enrollment")).management.pid).toBe(management.pid);

  await selectObservation("alpha");
  const register = button(operator, "Register object");
  const live = button(operator, "Camera");
  await expect(register.or(live).first()).toBeVisible();
  if (!(await register.isVisible())) await live.click();
  await register.click();
  const editor = operator.getByRole("dialog", { name: "Register object from camera" });
  await button(editor, "Freeze frame").click();
  await expect(editor.locator(".registration-source image"))
    .toHaveAttribute("href", /\/robots\/alpha\/enrollments\/blobs\//);
  await button(editor, "Include").click();
  const [point] = await sourceImagePoints(editor.locator(".registration-source"), [[0.10, 0.46]]);
  const selectionReply = operator.waitForResponse(reply => reply.request().method() === "PUT" &&
    reply.url().startsWith(draftPath + "/") && reply.url().endsWith("/selection"));
  await operator.mouse.click(...point);
  const selected = await read(selectionReply);
  await expect(button(editor, "Use this mask")).toBeEnabled({ timeout: 32000 });
  const completed = await read(operator.request.get(draftPath + "/" + selected.id));
  expect(completed.job.id).toBe(selected.job.id);
  expect(completed.image.frame_id).toBe(selected.image.frame_id);
  expect(scope(completed.image.frame_id)).toBe(scope(await camera("alpha")));
  expect(completed.job.result.source_image_sha).toBe(completed.image.canonical_sha);
  expect(completed.job.result.provenance.method).toBe("original_sam21_tiny_image_predictor");
  const maskHref = await editor.locator("#registration-mask image").getAttribute("href");
  const maskUrl = new URL(maskHref, operatorUrl);
  const mask = maskUrl.pathname.split("/").at(-1);
  expect(maskUrl.href).toBe(draftPath + "/blobs/" + mask);
  expect(completed.job.result.candidates.some(candidate => candidate.mask_sha === mask)).toBe(true);
  const blob = await operator.request.get(maskUrl.href);
  expect(blob.ok()).toBe(true);
  expect(createHash("sha256").update(await blob.body()).digest("hex")).toBe(mask);
  await blob.dispose();
  await shot(operator, "registration-mask");
  const children = (await readFile(`/proc/${management.pid}/task/${management.pid}/children`, "utf8"))
    .trim().split(/\s+/).filter(Boolean).map(Number);
  expect(children.length).toBeGreaterThan(0);
  await button(editor, "Discard draft").click();
  await expect(editor).toBeHidden();
  await openModules("alpha", row);
  await read(requestAction("alpha", "stop", "enrollment", row));
  await expect(ready).toHaveText("Off");
  await Promise.all([management.pid, ...children].map(pid =>
    expect.poll(() => exited(pid)).toBe(true)));
  return { pid: management.pid, children, refusal: refused.status(), completed, mask };
}

async function preview(target, box) {
  await expect(pin).toBeEnabled();
  const response = operator.waitForResponse(reply => reply.url() === `${robotPath(target)}/tracking/anchors`);
  await pin.click();
  const reply = await response;
  const pinned = await read(reply);
  expect(pinned.anchor.frame_id).toBe(reply.request().postDataJSON().frame_id);
  expect(scope(pinned.anchor.frame_id)).toBe(scope(await camera(target)));
  await operator.getByText("Keyboard box input", { exact: true }).click();
  const labels = ["left", "top", "right", "bottom"];
  for (const [i, label] of labels.entries()) {
    const pixels = Math.round(box[i] * (i % 2 ? pinned.anchor.height : pinned.anchor.width));
    await operator.getByLabel(`Target box ${label}`, { exact: true }).fill(String(pixels));
  }
  await button(operator, "Preview model mask").click();
  await expect(approve).toBeEnabled({ timeout: 15000 });
  const result = await session(target, pinned.id);
  expect(result.preview.anchor_image_sha).toBe(pinned.anchor.image_sha);
  expect(result.preview.provenance.method).toBe("original_sam21_tiny_and_original_cutie_base_mega");
  expect(result.preview.provenance.torch_threads).toBe(trackingThreads);
  expect(result.preview.provenance.weights["cutie-base-mega.pth"]).toMatch(/^[a-f0-9]{64}$/);
  expect(result.preview.candidates[result.preview.selected].foreground_pixels).toBeGreaterThan(0);
  return result;
}

const bravoBox = [0.58, 0.245, 0.82, 0.595];
const alphaBox = [0.42, 0.34, 0.56, 0.55];
let step = "pair both interfaces and observe Bravo with tracking off";
let pausedWorker;
let replacementSupervisor;
try {
  await operator.goto(operatorUrl);
  await operator.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(operator, "Open Field Console").click();
  await selectRobot("bravo");
  await expect(pin).toBeDisabled();
  const before = await camera("bravo");
  await expect.poll(() => camera("bravo")).not.toBe(before);
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  await openModules("bravo");
  await expect(trackingState).toHaveText("Off");
  await stage(step, { before, after: await camera("bravo"), status: await managed("bravo") });

  step = "enable Bravo tracking and attempt cross-feature contention";
  const bravo = await start("bravo");
  const registration = rowNamed("Camera registration");
  await openModules("alpha", registration);
  const refused = await requestAction("alpha", "start", "enrollment", registration);
  expect(refused.status()).toBe(409);
  expect(await refused.text()).toContain("bravo owns the fleet's CPU model slot (Tracking)");
  expect((await managed("bravo")).management.pid).toBe(bravo.pid);
  await stage(step, { ownership: bravo, rejection: refused.status() });

  step = "stop Bravo from Admin with a real preview pending operator approval";
  const oldBravo = await preview("bravo", bravoBox);
  await shot(operator, "bravo-preview");
  await openModules("bravo");
  await stop("bravo", bravo.pid);
  const bravoEnd = await session("bravo", oldBravo.id);
  expect(bravoEnd.status).toBe("interrupted");
  expect(bravoEnd.error_code).toBe("TRACKING_WORKER_STOPPED");
  expect(bravoEnd.generation).toBeGreaterThan(oldBravo.generation);
  await expect(approve).toHaveCount(0);
  const cameraWhileOff = await camera("bravo");
  await expect.poll(() => camera("bravo")).not.toBe(cameraWhileOff);
  await stage(step, { previous: oldBravo, terminal: bravoEnd, camera: await camera("bravo") });

  step = "transfer the released slot to original SAM registration and return it to tracking";
  const registrationEvidence = await registrationHandoff();
  expect((await session("bravo", oldBravo.id)).generation).toBe(bravoEnd.generation);
  await stage(step, registrationEvidence);

  step = "transfer the worker to Alpha and remove its real process during preview";
  await openModules("alpha");
  const alpha = await start("alpha");
  await selectRobot("alpha");
  const oldAlpha = await preview("alpha", alphaBox);
  expect(scope(oldAlpha.anchor.frame_id)).not.toBe(scope(oldBravo.anchor.frame_id));
  await ownedProcess(alpha.pid);
  process.kill(alpha.pid, "SIGKILL");
  await expect(trackingState).toHaveText("Fault");
  await expect(trackingRow.getByText("TRACKING_WORKER_EXITED", { exact: true })).toBeVisible();
  await expect(operator.getByRole("alert").filter({ hasText: "TRACKING_WORKER_UNAVAILABLE" })).toBeVisible();
  await expect(button(operator, "New target")).toBeDisabled();
  const alphaEnd = await session("alpha", oldAlpha.id);
  expect(alphaEnd.status).toBe("failed");
  expect(alphaEnd.observations).toHaveLength(0);
  await shot(operator, "crashed-operator");
  await shot(admin, "crashed-admin");
  await stage(step, { terminal: alphaEnd, admin: await managed("alpha") });

  step = "restart Alpha and observe the approved Cutie handoff on a fresh frame";
  const replacement = await start("alpha");
  expect(replacement.pid).not.toBe(alpha.pid);
  await button(operator, "New target").click();
  const fresh = await preview("alpha", alphaBox);
  expect(fresh.anchor.frame_id).not.toBe(oldAlpha.anchor.frame_id);
  const started = operator.waitForResponse(reply => reply.url() === `${robotPath("alpha")}/tracking/sessions/${fresh.id}/start`);
  await approve.click();
  await read(started);
  let outcome;
  await expect.poll(async () => {
    outcome = await session("alpha", fresh.id);
    return outcome.observations.some(record => record.observation_state !== "initialization_only") ||
      terminal.includes(outcome.status);
  }, { timeout: 15000 }).toBe(true);
  for (const observation of outcome.observations) {
    expect(observation.source).toBe("actual_original_cutie_inference");
    expect(scope(observation.frame_id)).toBe(scope(fresh.anchor.frame_id));
    expect(observation.mask_sha).toMatch(/^[a-f0-9]{64}$/);
  }
  let painted = null;
  if (outcome.observations.some(record => record.observation_state !== "initialization_only")) {
    await expect.poll(async () => {
      painted = await operator.evaluate(() => window.trackingPaint);
      return Boolean(painted);
    }, { timeout: 5000 }).toBe(true);
    const published = (await session("alpha", fresh.id)).observations;
    expect(published.some(record => record.sequence === painted.sequence && record.frame_id === painted.frame_id &&
      record.image_sha === painted.image_sha && record.mask_sha === painted.mask_sha)).toBe(true);
  }
  await shot(operator, "alpha-outcome");
  await stage(step, { worker: replacement, preview: fresh.preview, outcome, painted });
  expect((await session("alpha", oldAlpha.id)).status).toBe("failed");
  expect((await session("bravo", oldBravo.id)).status).toBe("interrupted");

  step = "stop Alpha and confirm both camera and original motion authority stay independent";
  const [alphaBefore, bravoBefore] = await Promise.all([camera("alpha"), camera("bravo")]);
  await stop("alpha", replacement.pid);
  await Promise.all([
    expect.poll(() => camera("alpha")).not.toBe(alphaBefore),
    expect.poll(() => camera("bravo")).not.toBe(bravoBefore),
  ]);
  expect((await robot("alpha")).control.armed).toBe(false);
  expect((await robot("bravo")).control.armed).toBe(false);
  const final = await session("alpha", fresh.id);
  expect(terminal).toContain(final.status);
  expect(final.stream.phase).toBe("closed");
  expect(final.stream.pending).toBe(0);
  await stage(step, { final, alphaCamera: await camera("alpha"), bravoCamera: await camera("bravo") });

  step = "lose the owned supervisor while Bravo still holds the CPU model slot";
  await openModules("bravo");
  const supervised = await start("bravo");
  const [lastAlpha, lastBravo] = await Promise.all([camera("alpha"), camera("bravo")]);
  const supervisor = Number(env.SCOUT_TEST_REGISTRATION_PID);
  const args = (await readFile(`/proc/${supervisor}/cmdline`, "utf8")).split("\0").filter(Boolean);
  expect(args).toContain("deployment.registration.supervisor");
  expect(args).toContain(env.SCOUT_FLEET_MANAGEMENT);
  process.kill(supervised.pid, "SIGSTOP");
  pausedWorker = supervised.pid;
  await expect.poll(async () => (await readFile(`/proc/${pausedWorker}/status`, "utf8"))
    .match(/^State:\s+(\w)/m)?.[1]).toBe("T");
  process.kill(supervisor, "SIGKILL");
  await expect(trackingRow.getByText("The host tracking supervisor is unavailable.")).toBeVisible();
  await trackingRow.locator("summary").click();
  await expect(trackingRow.locator("details")).toHaveJSProperty("open", false);
  const unavailable = await managed("bravo");
  const childState = (await readFile(`/proc/${pausedWorker}/status`, "utf8")).match(/^State:\s+(\w)/m)?.[1];
  await stage(step, {
    old_worker_pid: supervised.pid,
    childState,
    inventory: unavailable,
    statusLabel: await trackingState.textContent(),
    configurationLabel: await trackingRow.locator(".module-setting").textContent(),
  });
  await shot(admin, "supervisor-unavailable");
  expect(childState).toBe("T");
  expect(unavailable).toMatchObject({ status: "unknown", enabled: null });
  await expect(trackingRow.getByText("The host tracking supervisor is unavailable.")).toBeVisible();
  await expect(trackingState).toHaveText("Unknown");
  await expect(trackingRow.locator(".module-setting")).toHaveText("Unknown");
  await expect(button(trackingRow, "Start worker")).toHaveCount(0);
  await expect(button(trackingRow, "Stop worker")).toHaveCount(0);
  await expect(button(rowNamed("Telemetry"), "Stop recording")).toBeEnabled();
  expect((await overview("bravo")).worker?.alive ?? false).toBe(false);
  await Promise.all([
    expect.poll(() => camera("alpha")).not.toBe(lastAlpha),
    expect.poll(() => camera("bravo")).not.toBe(lastBravo),
  ]);
  await stage("confirm live sources remain available through model supervisor loss", { lastAlpha, lastBravo });
  if (env.SCOUT_TEST_ABORT_AFTER_MODEL_SUPERVISOR_LOSS === "1") {
    throw new Error("Requested test interruption after confirmed model supervisor loss.");
  }

  step = "retry Alpha Start before the stopped Bravo process releases the slot";
  const log = await open(`${artifacts}/replacement-registration-supervisor.log`, "w");
  try {
    replacementSupervisor = spawn(args[0], args.slice(1), { stdio: ["ignore", log.fd, log.fd] });
    await once(replacementSupervisor, "spawn");
  } finally {
    await log.close();
  }
  await openModules("alpha");
  const earlyStart = await requestAction("alpha", "start");
  await stage(step, {
    status: earlyStart.status(),
    response: await earlyStart.json(),
    old_worker_pid: pausedWorker,
    supervisor_pid: replacementSupervisor.pid,
    alpha_worker: (await managed("alpha")).management,
  });
  expect(earlyStart.status()).toBe(409);
  expect(await earlyStart.text()).toContain("still owns the host CPU model slot");
  expect((await managed("alpha")).management.pid).toBeNull();
  await expect(trackingRow.getByRole("alert")).toContainText("still owns the host CPU model slot");
  await shot(admin, "supervisor-slot-busy");

  step = "release Bravo and use a real Alpha preview through the replacement supervisor";
  process.kill(pausedWorker, "SIGCONT");
  pausedWorker = null;
  await expect.poll(() => exited(supervised.pid), { timeout: 12000 }).toBe(true);
  const recovered = await start("alpha", replacementSupervisor.pid);
  await selectRobot("alpha");
  const newTarget = button(operator, "New target");
  await expect(pin.or(newTarget)).toBeVisible();
  if (await newTarget.isVisible()) await newTarget.click();
  const recoveredPreview = await preview("alpha", alphaBox);
  expect(scope(recoveredPreview.anchor.frame_id)).toBe(scope(lastAlpha));
  expect(scope(await camera("bravo"))).toBe(scope(lastBravo));
  await shot(operator, "supervisor-recovered-preview");
  await stop("alpha", recovered.pid);
  const recoveredEnd = await session("alpha", recoveredPreview.id);
  expect(recoveredEnd.status).toBe("interrupted");
  expect((await session("alpha", fresh.id)).generation).toBe(final.generation);
  await stage(step, { recovered, recoveredPreview, recoveredEnd, bravoCamera: await camera("bravo") });
} catch (error) {
  report.failure = { step, message: String(error) };
  await shot(operator, "operator-failure").catch(() => {});
  await shot(admin, "admin-failure").catch(() => {});
  await save();
  throw error;
} finally {
  if (pausedWorker) process.kill(pausedWorker, "SIGCONT");
  if (replacementSupervisor?.pid && replacementSupervisor.exitCode === null &&
      replacementSupervisor.signalCode === null) {
    const exited = once(replacementSupervisor, "exit");
    const stopDeadline = setTimeout(() => replacementSupervisor.kill("SIGKILL"), 16000);
    replacementSupervisor.kill("SIGTERM");
    try {
      await exited;
    } finally {
      clearTimeout(stopDeadline);
    }
  }
  await browser.close();
}
