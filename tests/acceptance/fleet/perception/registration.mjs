import { createHash } from "node:crypto";
import { access, readFile } from "node:fs/promises";
import { setTimeout as wait } from "node:timers/promises";
import { chromium, expect, env, artifacts, operatorUrl, adminUrl, credential, button, holdResponse, sourceImagePoints } from "../support/browser.mjs";
import { writeFleetReport } from "../support/report.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const viewport = { width: 1190, height: 680 };
const operator = await browser.newPage({ viewport, hasTouch: true });
const admin = await browser.newPage({ viewport });
const target = "bravo";
const other = "alpha";
const enrollmentPath = id => operatorUrl + "/api/robots/" + id + "/enrollments";
const adminPath = id => adminUrl + "/api/fleet/robots/" + id + "/modules";
const row = admin.locator(".module-row").filter({ hasText: "Camera registration" });
const telemetryRow = admin.locator(".module-row").filter({ hasText: "psutil and MCAP" });
const status = row.locator(".module-runtime");
const dialog = operator.getByRole("dialog", { name: "Register object from camera" });
const approve = button(dialog, "Use this mask");
const name = "Orange block from Bravo";
const evidence = { stages: [] };
const save = () => writeFleetReport(artifacts + "/registration-results.json", evidence);
const stage = async (description, details) => {
  evidence.stages.push({ description, ...details });
  await save();
};
const screenshot = (page, name) => page.screenshot({ path: artifacts + "/registration-" + name + ".png" });
const json = async pending => {
  const response = await pending;
  expect(response.ok(), await response.text()).toBe(true);
  return response.json();
};
const overview = id => json(operator.request.get(enrollmentPath(id)));
const state = id => json(operator.request.get(operatorUrl + "/api/robots/" + id + "/state"));
const managed = async id => (await json(admin.request.get(adminPath(id)))).modules.find(module => module.id === "enrollment");
const draft = (id, robot = target) => json(operator.request.get(enrollmentPath(robot) + "/" + id));
const processExited = pid => access("/proc/" + pid).then(() => false, () => true);
let step = "pair the two separate browser sessions";

async function chooseModules(id) {
  const label = id === target ? "PuppyPi Bravo" : "PuppyPi Alpha";
  await button(admin.getByRole("article", { name: label }), "Modules").click();
  await row.locator("summary").click();
}

async function requestAction(action, id = target) {
  const received = admin.waitForResponse(response => response.url() === adminPath(id) + "/enrollment/" + action);
  await button(row, action === "start" ? "Start worker" : "Stop worker").click();
  return received;
}

async function start(id = target) {
  await json(requestAction("start", id));
  await expect(status).toHaveText("Ready", { timeout: 45000 });
  const { management } = await managed(id);
  expect(management.profile.worker_protocol).toBe(2);
  const command = (await readFile("/proc/" + management.pid + "/cmdline", "utf8")).split("\0");
  expect(command[0]).toContain("/.venv-tracking/bin/python");
  expect(command).toContain("teach_and_find.registration.worker");
  await expect.poll(async () => (await overview(id)).worker?.alive).toBe(true);
  return management;
}

async function confirmStopped(response, pid, id) {
  await json(response);
  await expect(status).toHaveText("Off");
  await expect.poll(() => processExited(pid)).toBe(true);
  expect((await overview(id)).enabled).toBe(false);
}

async function stop(pid, id = target) {
  await confirmStopped(requestAction("stop", id), pid, id);
}

async function stopWithLostResponse(pid, id) {
  const endpoint = adminPath(id) + "/enrollment/stop";
  const cameraBefore = (await state(id)).camera.frame_id;
  const deliveries = [];
  let posts = 0;
  const countStop = request => {
    if (request.method() === "POST" && request.url() === endpoint) posts += 1;
  };
  admin.on("request", countStop);
  await admin.route(endpoint, async route => {
    const reply = await route.fetch();
    deliveries.push(reply.status());
    await reply.dispose();
    await route.abort("connectionreset");
  }, { times: 1 });
  try {
    await button(row, "Stop worker").click();
    await expect(row.getByRole("alert")).toBeVisible();
    await expect(status).toHaveText("Off");
    await expect(button(row, "Start worker")).toBeEnabled();
    await expect.poll(() => processExited(pid)).toBe(true);
    const inventory = await managed(id);
    const live = await overview(id);
    let cameraAfter;
    await expect.poll(async () => {
      cameraAfter = (await state(id)).camera.frame_id;
      return cameraAfter;
    }).not.toBe(cameraBefore);
    const alert = await row.getByRole("alert").textContent();
    await stage("One real model Stop completed while the browser lost its acknowledgement", {
      deliveries, posts, pid, inventory, stopped: !live.enabled, cameraBefore, cameraAfter, alert,
    });
    await screenshot(admin, "lost-stop-acknowledgement");
    expect(deliveries).toEqual([200]);
    expect(posts).toBe(1);
    expect(inventory.status).toBe("off");
    expect(live.enabled).toBe(false);
    expect(cameraAfter.split(":")[0]).toBe(cameraBefore.split(":")[0]);
    expect(alert).toBe("Action acknowledgement could not be confirmed. Check the current status before retrying.");
  } finally {
    admin.off("request", countStop);
  }
}

async function stopAcrossModuleNavigation() {
  const endpoint = adminPath(target) + "/enrollment/stop";
  const before = (await managed(target)).management.pid;
  const held = await holdResponse(admin, endpoint);
  let posts = 0;
  const countStop = request => {
    if (request.method() === "POST" && request.url() === endpoint) posts += 1;
  };
  admin.on("request", countStop);
  try {
    await button(row, "Stop worker").click();
    const denied = await held.received();
    expect(denied).toMatchObject({ status: 409, body: { detail: expect.stringContaining("Pause or finish") } });
    await button(admin, "Evidence").click();
    await expect(row).toBeHidden();
    await button(admin, "Workers").click();
    await expect(row).toBeVisible();
    const action = row.locator(".module-management button");
    const observed = { text: await action.textContent(), disabled: await action.isDisabled() };
    await stage("Returned to the registration row before the real Stop response arrived", { denied, observed });
    await screenshot(admin, "filter-during-stop");
    expect(observed).toEqual({ text: "Working…", disabled: true });

    await chooseModules(other);
    await expect(status).toHaveText("Off");
    await expect(button(row, "Start worker")).toBeEnabled();
    await chooseModules(target);
    await expect(status).toHaveText("Ready");
    const returned = { text: await action.textContent(), disabled: await action.isDisabled() };
    await stage("Returned to Bravo from Alpha before the same Stop acknowledgement", { returned, posts });
    await screenshot(admin, "switch-robot-during-stop");
    expect(returned).toEqual({ text: "Working…", disabled: true });

    held.release();
    expect(await held.finished).toBe("released");
    await expect(row.getByRole("alert")).toContainText("Pause or finish");
    await button(admin, "Workers").click();
    await expect(row.getByRole("alert")).toContainText("Pause or finish");
    await button(admin, "All modules").click();
    expect(posts).toBe(1);
    expect((await managed(target)).management.pid).toBe(before);
  } finally {
    held.release();
    admin.off("request", countStop);
  }
}

async function stopWhileRefreshingModules(pid) {
  process.kill(pid, "SIGSTOP");
  const response = requestAction("stop");
  void response.catch(() => {});
  try {
    await expect.poll(async () => (await managed(target)).management.stopping, { timeout: 3500 }).toBe(true);
    const refresh = admin.waitForResponse(reply => reply.url() === adminPath(target) && reply.request().method() === "GET");
    await button(admin, "Refresh").click();
    const snapshot = await json(refresh);
    const registration = snapshot.modules.find(module => module.id === "enrollment");
    expect(registration.management).toMatchObject({ pid, stopping: true, action: null });
    await expect(status).toHaveText("Waiting");
    await expect(button(row, "Working…")).toBeDisabled();
    await screenshot(admin, "refresh-during-stop");
    await stage("Refreshing Admin during a real worker stop retained its pending control", { registration });
  } finally {
    if (!await processExited(pid)) process.kill(pid, "SIGCONT");
  }
  await confirmStopped(response, pid, target);
}

async function chooseRobot(id) {
  await operator.getByRole("combobox", { name: "Select robot" }).selectOption(id);
  await operator.waitForURL(operatorUrl + "/robots/" + id);
  await button(operator, "Observe").click();
  await expect(operator.getByText("Ready to observe", { exact: true })).toBeVisible();
}

async function openEditor() {
  await button(operator, "Register object").click();
  await expect(dialog).toBeVisible();
}

async function sourcePoints(points) {
  const svg = dialog.locator(".registration-source");
  await expect(svg).toBeVisible();
  return sourceImagePoints(svg, points);
}

async function selection(gesture) {
  const received = operator.waitForResponse(response =>
    response.url().endsWith("/selection") && response.request().method() === "PUT");
  await gesture();
  return json(received);
}

const box = async () => {
  // Position observed on Bravo's actual diagnostic camera, normalized for the deployed resolution.
  const [first, last] = await sourcePoints([[0.58, 0.245], [0.82, 0.595]]);
  await operator.mouse.move(...first);
  await operator.mouse.down();
  await operator.mouse.move(...last, { steps: 4 });
  await operator.mouse.up();
};

async function checkBlob(sha) {
  const response = await operator.request.get(enrollmentPath(target) + "/blobs/" + sha);
  expect(response.status()).toBe(200);
  expect(createHash("sha256").update(await response.body()).digest("hex")).toBe(sha);
  const foreign = await operator.request.get(enrollmentPath(other) + "/blobs/" + sha);
  expect(foreign.status()).toBe(404);
  return sha;
}

async function workerChildren(pid) {
  const children = await readFile(`/proc/${pid}/task/${pid}/children`, "utf8");
  return children.trim().split(/\s+/).filter(Boolean).map(Number);
}

async function exerciseNativeModelLoss(worker) {
  await chooseRobot(target);
  await openEditor();
  await button(dialog, "Freeze frame").click();
  const pinned = await selection(box);
  await expect(approve).toBeEnabled({ timeout: 32000 });
  const initial = (await draft(pinned.id)).job;
  await button(dialog, "Refine this mask").click();
  await button(dialog, "Include").click();
  const [point] = await sourcePoints([[0.70, 0.42]]);
  const children = await workerChildren(worker.pid);
  const commands = await Promise.all(children.map(pid => readFile(`/proc/${pid}/cmdline`, "utf8")));
  const modelPid = children[commands.findIndex(command => command.includes("multiprocessing.spawn"))];
  expect(modelPid).toBeGreaterThan(0);
  process.kill(modelPid, "SIGSTOP");
  let pending;
  try {
    pending = await selection(() => operator.mouse.click(...point));
    await expect.poll(async () => (await draft(pending.id)).job.status).toBe("running");
  } finally {
    process.kill(modelPid, "SIGKILL");
  }

  await expect.poll(async () => (await draft(pending.id)).job.status).toBe("failed");
  await expect(status).toHaveText("Fault");
  await expect.poll(async () => (await Promise.all([worker.pid, ...children].map(processExited))).every(Boolean)).toBe(true);
  const failed = await draft(pending.id);
  const fault = await managed(target);
  await screenshot(operator, "native-model-lost");
  await screenshot(admin, "native-model-admin-fault");
  await stage("Native SAM child exited during a running box selection", {
    modelPid, worker: worker.pid, frame: pending.image.frame_id, job: failed.job, admin: fault,
    operator: await dialog.getByRole("alert").textContent(),
  });
  expect(failed.status).toBe("editing");
  expect(failed.job.id).toBe(pending.job.id);
  expect(failed.job.request.parent.job_id).toBe(initial.id);
  expect(failed.job.request.parent.logits_sha).toBe(initial.result.logits_sha);
  expect(failed.job.result).toBeNull();
  expect(failed.image.canonical_sha).toBe(pending.image.canonical_sha);
  expect(failed.job.error.code).toBe("SAM_PROCESS_EXITED");
  expect(fault.error).toBe(failed.job.error.code);
  await expect(dialog.getByRole("alert")).toContainText("Required SAM process exited");
  await expect(approve).toBeDisabled();
  await expect(button(dialog, "Retry selection")).toBeDisabled();

  const telemetry = suffix => json(operator.request.get(operatorUrl + `/api/robots/${target}/telemetry${suffix}`));
  const archive = await telemetry("");
  const live = await telemetry("/live?limit=2");
  const alpha = (await state(other)).camera.frame_id;
  await telemetryRow.locator("summary").click();
  for (const [action, label] of [["stop", "Stop recording"], ["start", "Start recording"]]) {
    const response = admin.waitForResponse(reply => reply.url() === adminPath(target) + "/telemetry/" + action);
    await button(telemetryRow, label).click();
    await json(response);
    if (action === "stop") expect((await telemetry("")).active_id).toBeNull();
  }
  const resumed = await telemetry("");
  expect(resumed.active_id).toBeTruthy();
  expect(resumed.active_id).not.toBe(archive.active_id);
  const previous = resumed.sessions.find(session => session.id === archive.active_id);
  expect(previous.bytes).toBeGreaterThan(0);
  expect(previous.status).toBe(previous.dropped ? "incomplete" : "completed");
  expect(previous.reason).toBe(previous.dropped ? "archive_gaps" : "operator_stopped");
  // The archive action may return before the next independent Live sample.
  let currentLive;
  await expect.poll(async () => {
    currentLive = await telemetry("/live?limit=2");
    expect(currentLive.stream_id).toBe(live.stream_id);
    const currentFrame = currentLive.current.camera.frame_id;
    return currentLive.current.received_ns > live.current.received_ns &&
      Boolean(currentFrame && currentFrame !== live.current.camera.frame_id);
  }, { timeout: 3000, message: "Bravo supplies fresh Live data across the archive restart" }).toBe(true);
  let alphaAfter;
  await expect.poll(async () => {
    alphaAfter = (await state(other)).camera.frame_id;
    return Boolean(alphaAfter && alphaAfter !== alpha);
  }, { timeout: 3000 }).toBe(true);
  await stage("Telemetry Stop and Start in Admin recovered a new archive while registration remained faulted", {
    previous, current: resumed.active_id, stream: currentLive.stream_id,
    live_received_ns: [live.current.received_ns, currentLive.current.received_ns],
    live_camera_frames: [live.current.camera.frame_id, currentLive.current.camera.frame_id],
    alpha_camera_frames: [alpha, alphaAfter],
  });

  const resumedWorker = await start();
  await expect(dialog.locator(".registration-source image")).toHaveAttribute("href", new RegExp(pending.image.canonical_sha));
  const retry = await selection(() => button(dialog, "Retry selection").click());
  expect(retry.id).toBe(pending.id);
  expect(retry.job.id).not.toBe(pending.job.id);
  expect(retry.job.request).toEqual(failed.job.request);
  expect(retry.job.prompt).toEqual(failed.job.prompt);
  await expect(approve).toBeEnabled({ timeout: 32000 });
  const completed = await draft(retry.id);
  expect(completed.job.result.provenance.method).toBe("original_sam21_tiny_image_predictor");
  expect(completed.image.canonical_sha).toBe(pending.image.canonical_sha);
  await screenshot(operator, "native-model-retry");
  await button(dialog, "Discard draft").click();
  await expect(dialog).toBeHidden();
  await stage("Same Admin tab restarted original SAM; an explicit retry produced a mask on the exact frozen source", {
    draft: pending.id, failed: pending.job.id, retried: retry.job.id, resumedWorker: resumedWorker.pid,
    model: completed.job.result.provenance,
  });
  return resumedWorker;
}

try {
  await operator.goto(operatorUrl);
  await operator.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(operator, "Open Field Console").click();
  await chooseRobot(target);
  const otherFrame = (await state(other)).camera.frame_id;
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  await chooseModules(target);
  await expect(status).toHaveText("Off");

  step = "launch original SAM and test contention with Alpha";
  const initial = await start();
  await screenshot(admin, "ready");
  await chooseModules(other);
  const rejected = await requestAction("start", other);
  expect(rejected.status()).toBe(409);
  await expect(row.getByRole("alert")).toContainText("bravo owns the fleet's CPU registration slot");
  expect((await managed(target)).management.pid).toBe(initial.pid);
  expect((await overview(other)).enabled).toBe(false);
  await chooseModules(target);
  await stage("Admin started the actual SAM worker; Alpha launch was rejected", { initial, response: rejected.status() });

  step = "freeze Bravo and pause its outstanding selection";
  const previousZero = (await state(target)).control.last_ack_at;
  const stationaryRequest = operator.waitForResponse(response =>
    response.url() === operatorUrl + "/api/robots/bravo/stop?stationary_only=true" &&
    response.request().method() === "POST");
  await openEditor();
  expect((await stationaryRequest).status()).toBe(200);
  await button(dialog, "Freeze frame").click();
  await expect(dialog.locator(".registration-source image")).toHaveAttribute("href", /\/robots\/bravo\/enrollments\/blobs\//);
  const stationary = (await state(target)).control;
  expect(stationary.armed).toBe(false);
  expect(stationary.stop_acknowledged).toBe(true);
  expect(stationary.last_ack_at).toBeTruthy();
  expect(stationary.last_ack_at).not.toBe(previousZero);
  step = "switch Admin robots while Bravo's registration Stop acknowledgement is held";
  await stopAcrossModuleNavigation();
  expect((await managed(target)).management.pid).toBe(initial.pid);
  step = "pause Bravo's outstanding selection and transfer its worker slot";
  const first = await selection(box);
  expect(["pending", "running"]).toContain(first.job.status);
  const pausedReply = operator.waitForResponse(response => response.url().endsWith("/pause")
    && response.request().method() === "POST");
  await button(dialog, "Pause and close registration").click();
  const paused = await json(pausedReply);
  expect(paused.status).toBe("paused");
  expect(paused.revision).toBeGreaterThan(first.job.revision);
  await expect(dialog).toBeHidden();
  await stopWhileRefreshingModules(initial.pid);
  const interrupted = await draft(first.id);
  expect(interrupted.job.id).toBe(first.job.id);
  expect(interrupted.job.status).toBe("cancelled");
  await stage("Stop was blocked while editing; Back cancelled the real selection and enabled Stop", {
    frame: first.image.frame_id, draft: first.id, job: first.job.id, jobAtPause: paused.job.status,
    registrationZeroAcknowledgedAt: stationary.last_ack_at,
  });

  step = "transfer the actual CPU worker to Alpha, use it, then return to Bravo";
  await chooseModules(other);
  const transferred = await start(other);
  await chooseRobot(other);
  await openEditor();
  await button(dialog, "Freeze frame").click();
  await expect(dialog.locator(".registration-source image")).toHaveAttribute("href", /\/robots\/alpha\/enrollments\/blobs\//);
  await button(dialog, "Include").click();
  const [blueBlock] = await sourcePoints([[0.10, 0.46]]);
  const picked = await selection(() => operator.touchscreen.tap(...blueBlock));
  await expect(approve).toBeEnabled({ timeout: 32000 });
  const alphaSelection = (await draft(picked.id, other)).job;
  expect(alphaSelection.result.provenance.method).toBe("original_sam21_tiny_image_predictor");
  expect((await overview(target)).enabled).toBe(false);
  expect((await draft(first.id)).status).toBe("paused");
  expect(picked.image.frame_id.split(":")[0]).not.toBe(first.image.frame_id.split(":")[0]);
  await screenshot(operator, "alpha-touch-selection");
  await button(dialog, "Discard draft").click();
  await expect(dialog).toBeHidden();
  step = "lose the browser response after a completed Alpha worker Stop";
  await stopWithLostResponse(transferred.pid, other);
  await chooseRobot(target);
  await chooseModules(target);
  await stage("Transferred the worker to Alpha, completed a real touch selection and returned to Bravo", {
    alphaWorker: transferred.pid, alphaFrame: picked.image.frame_id, alphaJob: alphaSelection.id,
    bravoDraft: first.id, bravoFrame: first.image.frame_id,
  });

  step = "restart, resume the same frozen source and refine a SAM candidate";
  const restarted = await start();
  expect(restarted.pid).not.toBe(initial.pid);
  await openEditor();
  await expect(dialog.locator(".registration-source image")).toHaveAttribute("href", new RegExp(first.image.canonical_sha));
  await expect(approve).toBeDisabled();
  const next = await selection(box);
  expect(next.image.id).toBe(first.image.id);
  await expect(approve).toBeEnabled({ timeout: 32000 });
  const parent = (await draft(first.id)).job;
  expect(parent.id).toBe(next.job.id);
  await button(dialog, "Refine this mask").click();
  await button(dialog, "Include").click();
  const [point] = await sourcePoints([[0.70, 0.42]]);
  const refined = await selection(() => operator.mouse.click(...point));
  expect(refined.job.request.parent.job_id).toBe(parent.id);
  expect(refined.job.request.parent.logits_sha).toBe(parent.result.logits_sha);
  await expect(approve).toBeEnabled({ timeout: 32000 });
  const final = (await draft(first.id)).job;
  expect(final.result.provenance.method).toBe("original_sam21_tiny_image_predictor");
  await screenshot(operator, "refinement");
  await approve.click();
  await button(dialog, "Confirm this view").click();
  await dialog.getByLabel("Object name", { exact: true }).fill(name);
  await dialog.getByRole("checkbox", { name: "These views show the same intended object." }).check();
  const commitReply = operator.waitForResponse(response => response.url().endsWith("/commit"));
  await button(dialog, "Save to library").click();
  const committed = await json(commitReply);
  const view = committed.references[0].lineage;
  expect(view.source.frame_id).toBe(first.image.frame_id);
  expect(view.approved_by).toBeTruthy();
  expect(view.mask_lineage.some(record => record.job_id === parent.id)).toBe(true);
  const hashes = [view.source.source_jpeg_sha, view.mask_sha, view.crop_sha];
  await Promise.all(hashes.map(checkBlob));
  await button(dialog, "Open library").click();
  await expect(operator.getByText(name, { exact: true }).first()).toBeVisible();
  await screenshot(operator, "saved");
  await stage("Original SAM refinement and exact source/mask/crop survived saving; Alpha denied those assets", {
    reference: committed.id, refinedJob: final.id, model: final.result.provenance, hashes,
  });

  if (env.SCOUT_INTERRUPT_AFTER_REGISTRATION_SAVE === "1") {
    step = "wait at the saved Library reference with the model worker still running";
    await operator.getByRole("button").filter({ has: operator.getByRole("heading", { name, exact: true }) }).click();
    const history = operator.getByRole("dialog", { name, exact: true });
    const referenceImage = history.getByAltText("Reference image", { exact: true });
    await expect.poll(() => referenceImage.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    await history.getByText("Reference methods and provenance", { exact: true }).click();
    await expect(history.locator(".registration-lineage")).toContainText(view.source.frame_id);
    await screenshot(operator, "saved-reference-open");
    const children = await workerChildren(restarted.pid);
    expect(children.length).toBeGreaterThan(0);
    expect((await overview(target)).worker?.alive).toBe(true);
    expect((await managed(target)).management.pid).toBe(restarted.pid);
    expect(final.result.provenance.device).toBe("cpu");
    await writeFleetReport(artifacts + "/registration-interrupt-checkpoint.json", {
      reference: committed.id, frame: view.source.frame_id, hashes, worker: restarted.pid,
      children, supervisor: Number(env.SCOUT_TEST_REGISTRATION_PID), model: final.result.provenance,
    });
    await wait(30000);
    throw new Error("The lifecycle harness did not interrupt the public launcher.");
  }

  step = "check post-save restart and cut the worker supervisor";
  await stop(restarted.pid);
  let last = await start();
  const library = await json(operator.request.get(operatorUrl + "/api/robots/" + target + "/objects"));
  expect(library.some(record => record.id === committed.id)).toBe(true);
  await Promise.all(hashes.map(checkBlob));
  expect((await state(other)).camera.frame_id).not.toBe(otherFrame);
  expect((await state(other)).control.armed).toBe(false);
  expect((await state(target)).control.armed).toBe(false);
  step = "lose the native SAM process during a real selection and restore it from Admin";
  last = await exerciseNativeModelLoss(last);
  step = "cut the supervisor after the worker and draft recover";
  const children = await workerChildren(last.pid);
  expect(children.length).toBeGreaterThan(0);
  process.kill(Number(env.SCOUT_TEST_REGISTRATION_PID), "SIGKILL");
  await expect.poll(async () => (await overview(target)).enabled).toBe(false);
  await expect.poll(async () => (await Promise.all([last.pid, ...children].map(processExited))).every(Boolean),
    { timeout: 12000 }).toBe(true);
  await expect(row.getByText("The host registration supervisor is unavailable.")).toBeVisible();
  await Promise.all(hashes.map(checkBlob));
  await stage("Worker and its children exited after owned supervisor loss; camera and stored evidence remained", {
    worker: last.pid, children, alphaFrame: (await state(other)).camera.frame_id,
    bravoFrame: (await state(target)).camera.frame_id,
  });
} catch (error) {
  evidence.failure = { step, message: String(error) };
  await screenshot(operator, "operator-failure").catch(() => {});
  await screenshot(admin, "admin-failure").catch(() => {});
  await save();
  throw error;
} finally {
  await browser.close();
}
