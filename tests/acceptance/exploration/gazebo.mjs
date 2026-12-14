// Only for a dedicated loopback Gazebo test session. No motion or GPU requests.
import { chromium, expect } from "../../../web/node_modules/@playwright/test/index.mjs";
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";

const [session, output] = process.argv.slice(2);
if (!session || !output) throw Error("Supply a native Gazebo session and a new evidence directory");
const manifest = JSON.parse(readFileSync(join(session, "manifest.json"), "utf8"));
const { backend, app_port, camera_hz, camera_drop_every } = manifest.profile;
expect(backend).toBe("hiwonder_sdk_qemu_v1");
const url = "http://127.0.0.1:" + app_port;
const pairing = readFileSync(join(session, "pairing-code.txt"), "utf8").trim();
const evidence = resolve(output);
mkdirSync(evidence);
const report = {
  passed: false,
  url,
  backend,
  camera_hz,
  camera_drop_every,
  container: manifest.container_name,
  errors: [],
  writes: [],
  transitions: [],
};
const endpoint = "/api/exploration/settings";
const browser = await chromium.launch({ args: ["--disable-gpu"] });

try {
  const page = await browser.newPage({ viewport: { width: 1240, height: 820 } });
  page.setDefaultTimeout(10000);
  page.on("pageerror", (error) => report.errors.push(error.message));
  await page.addInitScript(() => {
    window.painted = [];
    addEventListener("puppypi-camera-painted", (event) =>
      window.painted.push(event.detail.frame_id),
    );
  });
  const get = async (path) => {
    const response = await page.request.get(url + path);
    expect(response.ok()).toBeTruthy();
    return response.json();
  };
  const stable = async () => {
    const { mode, control, camera } = await get("/api/state");
    expect(mode).toBe("simulation");
    expect(camera.provenance.simulation.backend).toBe(backend);
    expect(control.armed).toBe(false);
    expect(control.fault).toBeFalsy();
    report.transitions.push({
      frame: camera.frame_id,
      armed: control.armed,
      source: camera.provenance.source,
    });
  };
  const click = (name) => page.getByRole("button", { name, exact: true }).click();
  const field = (name) => page.getByRole("spinbutton", { name, exact: true });
  const shot = async (name) => {
    await page.mouse.move(0, 0);
    await page.screenshot({ path: join(evidence, name + ".png"), animations: "disabled" });
  };
  const save = async () => {
    const ack = page.waitForResponse(
      (r) => r.url() === url + endpoint && r.request().method() === "PUT",
    );
    await click("Save changes");
    const response = await ack;
    expect(response.status()).toBe(200);
    await expect(page.getByText("Saved to Scout")).toBeVisible();
    const updated = await response.json();
    expect(await get(endpoint)).toEqual(updated);
    return updated;
  };
  await page.goto(url);
  await page.getByLabel("Pairing code").fill(pairing);
  await click("Open Field Console");
  await click("Drive");
  await page.waitForFunction(() => new Set(window.painted).size >= 2);
  await stable();
  report.before = await get(endpoint);
  expect(report.before.settings).toEqual(report.before.defaults);
  expect(report.before.host.follow_enabled).toBe(false);
  expect(report.before.host.mapping_enabled).toBe(false);
  await shot("drive");
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname;
    if (request.method() !== "GET" && path !== "/api/control-observations")
      report.writes.push(request.method() + " " + path);
  });
  await click("Console settings");
  await shot("entry");
  await click("Exploration settings");
  await expect(field("Max VLA loops")).toHaveValue(String(report.before.defaults.vla.max_loops));
  await shot("defaults");
  await field("Max VLA loops").fill("84");
  await field("Loops per target").fill("22");
  await field("Inference rate limit").fill("1.5");
  await field("Run time limit").fill("10");
  await expect(page.getByLabel("Effective call limit")).toContainText("15 / 84");
  await expect(page.getByText("Time and rate cap", { exact: false })).toBeVisible();
  await shot("draft");
  await click("Mission");
  await field("Coverage goal").fill("88");
  await click("Mapping");
  await field("Map stream rate").fill("2.5");
  await click("Team");
  await field("Robot limit").fill("3");
  await click("VLA limits");
  report.saved = await save();
  expect(report.saved.revision).toBe(report.before.revision + 1);
  expect(report.saved.settings.exploration.target_coverage).toBe(0.88);
  expect(report.saved.settings.vla.max_loops).toBe(84);
  expect(report.saved.settings.mapping.stream_hz).toBe(2.5);
  expect(report.saved.settings.multi_agent.max_agents).toBe(3);
  await shot("saved");
  report.painted = await page.evaluate(() => window.painted);
  await stable();
  await page.reload();
  await click("Console settings");
  await click("Exploration settings");
  await expect(field("Max VLA loops")).toHaveValue("84");
  for (const [width, height] of [
    [900, 420],
    [667, 375],
    [390, 844],
  ]) {
    await page.setViewportSize({ width, height });
    await shot("reloaded-" + width);
  }
  await click("Reset defaults");
  expect((await get(endpoint)).settings).toEqual(report.saved.settings);
  report.restored = await save();
  expect(report.restored.settings).toEqual(report.before.defaults);
  expect(report.restored.revision).toBe(report.saved.revision + 1);
  await stable();
  expect(report.writes).toEqual(["PUT " + endpoint, "PUT " + endpoint]);
  expect(report.errors).toEqual([]);
  report.passed = true;
  console.log("Gazebo settings round trip passed", report.transitions, report.writes);
} catch (error) {
  report.errors.push(String(error));
  throw error;
} finally {
  writeFileSync(join(evidence, "report.json"), JSON.stringify(report, null, 2));
  await browser.close();
}
