import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { join } from "node:path";
import { runSimulatorAction } from "../support/admin.mjs";
import { adminUrl, artifacts, button, chromium, credential, expect, operatorUrl } from "../support/browser.mjs";
import { writeFleetReport } from "../support/report.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const operator = await browser.newPage({ viewport: { width: 1200, height: 720 }, acceptDownloads: true });
const admin = await browser.newPage({ viewport: { width: 1200, height: 720 } });
const row = admin.getByRole("article", { name: "PuppyPi Bravo" });
const telemetry = operator.getByRole("dialog", { name: "Telemetry Console" });
const liveState = telemetry.locator(".telemetry-state");
const cameraNotice = telemetry.getByText("Robot camera disconnected.", { exact: true });
const endpoint = id => operatorUrl + "/api/robots/" + id + "/telemetry";
const session = frameId => frameId.split(":")[0];
const report = {};
let step = "pair, open Bravo Telemetry and observe its existing archive";

async function read(url) {
  const response = await operator.request.get(url, { timeout: 4500 });
  try {
    expect(response.ok()).toBe(true);
    return await response.json();
  } finally {
    await response.dispose();
  }
}
const live = (id = "bravo") => read(endpoint(id) + "/live?limit=200");
const archive = () => read(endpoint("bravo"));
const recordsUrl = ident => endpoint("bravo") + "/sessions/" + ident + "/records?limit=500";
const offlineHosts = rows => rows.filter(record => record.kind === "host" && record.payload.connected === false);
const cleanGap = record => record.payload.camera === null && record.frame_id === null && record.sha256 === null;

async function savedImage(ident, frameId) {
  const response = await operator.request.get(endpoint("bravo") + "/sessions/" + ident + "/image", {
    params: { frame_id: frameId }, timeout: 4500,
  });
  try {
    expect(response.status()).toBe(200);
    return createHash("sha256").update(await response.body()).digest("hex");
  } finally {
    await response.dispose();
  }
}

function inspectExport(path) {
  return JSON.parse(execFileSync(".venv-dev/bin/python", ["-c", `
import base64
import hashlib
import json
import sys
from mcap.reader import make_reader

with open(sys.argv[1], "rb") as source:
    reader = make_reader(source, validate_crcs=True)
    manifest = None
    hosts = []
    images = {}
    for _, _, message in reader.iter_messages(log_time_order=False):
        value = json.loads(message.data)
        if value["type"] == "manifest":
            manifest = value["session"]["id"]
        elif value["record"]["kind"] == "host":
            hosts.append(value["record"])
        if frame := value.get("frame"):
            images[frame["id"]] = hashlib.sha256(base64.b64decode(frame["jpeg_base64"])).hexdigest()
    print(json.dumps({"profile": reader.get_header().profile, "archive": manifest,
                      "hosts": hosts, "images": images}))
`, path], { encoding: "utf8", maxBuffer: 4 * 1024 * 1024, timeout: 15000 }));
}

try {
  await operator.goto(operatorUrl);
  await operator.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(operator, "Open Field Console").click();
  await operator.getByRole("combobox", { name: "Select robot" }).selectOption("bravo");
  await operator.waitForURL(operatorUrl + "/robots/bravo");
  await button(operator, "Telemetry").click();
  await expect(telemetry).toBeVisible();
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  await expect(row.getByRole("status")).toHaveText("Ready");
  await operator.bringToFront();
  await expect(liveState).toContainText("Current");
  const active = (await archive()).active_id;
  expect(active).toBeTruthy();
  let original;
  await expect.poll(async () => {
    original = (await read(recordsUrl(active))).records.find(record => record.kind === "host" && record.sha256);
    return original?.frame_id;
  }).toBeTruthy();
  expect(await savedImage(active, original.frame_id)).toBe(original.sha256);
  const before = await live();
  expect(before.current.camera?.frame_id).toBeTruthy();
  const oldSource = session(before.current.camera.frame_id);
  const peers = await Promise.all(["alpha", "charlie"].map(async id => [id, await live(id)]));

  step = "stop Bravo and observe the still-current host and process samples";
  const stopped = await runSimulatorAction(admin, row, "bravo", "stop");
  expect(stopped.stop.sdk.request_id).toBe(stopped.stop.request_id);
  let offline;
  await expect.poll(async () => {
    offline = await live();
    return offline.current.connected;
  }).toBe(false);
  const firstOfflineNs = offline.current.received_ns;
  let during;
  await expect.poll(async () => {
    during = await live();
    return during.resources.sampled_ns > offline.resources.sampled_ns &&
      offlineHosts(during.records).filter(record => record.received_ns > firstOfflineNs).length >= 4;
  }).toBe(true);
  expect(during.current.connected).toBe(false);
  expect(during.stream_id).toBe(before.stream_id);
  await operator.bringToFront();
  await expect(liveState).toContainText("Current");
  await expect.poll(async () => Number(await liveState.getAttribute("data-sample-ns"))).toBeGreaterThan(firstOfflineNs);
  report.outage = {
    stopped, current: during.current, records: offlineHosts(during.records),
    first_process_sample_ns: offline.resources.sampled_ns, last_process_sample_ns: during.resources.sampled_ns,
    ui: await liveState.innerText(), camera_notice: await cameraNotice.isVisible(),
  };
  await operator.screenshot({ path: join(artifacts, "telemetry-during-outage.png") });

  step = "start Bravo and observe the original host stream with a new camera";
  const started = await runSimulatorAction(admin, row, "bravo", "start");
  let after;
  await expect.poll(async () => {
    after = await live();
    return Boolean(after.current.connected && after.current.camera?.frame_id &&
      session(after.current.camera.frame_id) !== oldSource);
  }).toBe(true);
  expect(after.stream_id).toBe(before.stream_id);
  expect(after.current.control.armed).toBe(false);
  expect((await archive()).active_id).toBe(active);
  for (const [id, previous] of peers) {
    const current = await live(id);
    expect(current.stream_id).toBe(previous.stream_id);
    expect(session(current.current.camera.frame_id)).toBe(session(previous.current.camera.frame_id));
    expect(current.current.camera.frame_id).not.toBe(previous.current.camera.frame_id);
  }
  const newSource = session(after.current.camera.frame_id);
  const newFrameStored = record => record.kind === "host" && record.sha256 && session(record.frame_id) === newSource;
  await expect.poll(async () => (await read(recordsUrl(active))).records.some(newFrameStored)).toBe(true);
  expect(await savedImage(active, original.frame_id)).toBe(original.sha256);
  report.recovery = { started, original, new_source: newSource, stream: after.stream_id, archive: active };

  step = "inspect the actual historical disconnect event and export both camera sessions";
  await operator.bringToFront();
  await expect(cameraNotice).not.toBeVisible();
  await telemetry.getByRole("combobox", { name: "Telemetry session" }).selectOption(active);
  await button(telemetry, "Events").click();
  const disconnect = telemetry.getByRole("button", { name: /camera_disconnected.*Camera unavailable/i });
  await expect(disconnect).toHaveCount(1);
  await disconnect.click();
  const eventImage = telemetry.getByAltText("Original telemetry frame");
  await expect.poll(() => eventImage.evaluate(img => img.naturalWidth)).toBeGreaterThan(0);
  await expect(telemetry.locator(".telemetry-event-detail pre")).toContainText("latest_known_at_event_receipt_not_causal_proof");
  await operator.screenshot({ path: join(artifacts, "telemetry-history-disconnect.png") });
  await button(telemetry, "Sessions").click();
  const download = operator.waitForEvent("download");
  await button(telemetry, "Export this page · MCAP").click();
  const file = await download;
  const path = join(artifacts, "telemetry-camera-restart.mcap");
  await file.saveAs(path);
  const exported = inspectExport(path);
  const exportedOffline = offlineHosts(exported.hosts);
  report.export = {
    profile: exported.profile, archive: exported.archive, retained: exported.images,
    host_samples: exported.hosts.length, disconnected_samples: exportedOffline.length,
    disconnected_with_frame: exportedOffline.filter(record => record.frame_id).length,
  };

  step = "verify live and exported camera gaps without conflating host, event and image state";
  expect(report.outage.camera_notice).toBe(true);
  expect(report.outage.current.camera).toBeNull();
  expect(report.outage.records.length).toBeGreaterThan(0);
  expect(report.outage.records.every(cleanGap)).toBe(true);
  expect(exported.profile).toBe("scout.telemetry.v1");
  expect(exported.archive).toBe(active);
  expect(exported.images[original.frame_id]).toBe(original.sha256);
  expect(Object.keys(exported.images).some(frameId => session(frameId) === newSource)).toBe(true);
  expect(exportedOffline.length).toBeGreaterThan(0);
  expect(exportedOffline.every(cleanGap)).toBe(true);
  report.status = "PASS";
} catch (error) {
  report.failure = { step, message: String(error) };
  await operator.screenshot({ path: join(artifacts, "telemetry-camera-restart-failure.png") }).catch(() => {});
  throw error;
} finally {
  await writeFleetReport(join(artifacts, "telemetry-camera-restart.json"), report);
  await browser.close();
}
