// Opt-in real Gazebo browser probe. Requires an already running owned session.
// This is authored-input simulator evidence, never a physical-phone measurement.
import { chromium } from "../../../web/node_modules/playwright-core/index.mjs";
import { readFile, writeFile, mkdir } from "node:fs/promises";
import { execFileSync, spawn } from "node:child_process";
import { createWriteStream } from "node:fs";
import path from "node:path";

const run = path.resolve(process.argv[2]);
const manifest = JSON.parse(await readFile(path.join(run, "manifest.json"), "utf8"));
const url = process.argv[3] || `http://127.0.0.1:${manifest.profile.app_port}`;
const token = await readFile(path.join(run, "pairing-code.txt"), "utf8");
const out = path.join(run, "browser-" + Date.now());
await mkdir(out, { recursive: true });
const observer = spawn("docker", ["exec", "-i", manifest.container_name, "bash", "-c",
  "source /opt/ros/noetic/setup.bash && python3 -"], { stdio: ["pipe", "pipe", "pipe"] });
observer.stdout.pipe(createWriteStream(path.join(out, "physics-observer.json")));
observer.stderr.pipe(createWriteStream(path.join(out, "physics-observer.stderr")));
observer.stdin.end(`import rospy,time,json
from gazebo_msgs.srv import GetModelState
rospy.init_node('evaluation_only_pose_observer',anonymous=True,disable_rostime=True)
model=rospy.ServiceProxy('/gazebo/get_model_state',GetModelState)
records=[]; start=time.monotonic()
while time.monotonic()-start<100:
 m=model('puppy','world');q=m.pose.orientation
 records.append({'unix_ms':time.time()*1000,'xyz':[m.pose.position.x,m.pose.position.y,m.pose.position.z],'quat':[q.x,q.y,q.z,q.w]})
 time.sleep(.1)
print(json.dumps({'scope':'evaluation-only simulator pose; not supplied to controller','trajectory':records}))
`);
const observerDone = new Promise((resolve) => observer.on("close", resolve));
const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({ viewport: { width: 900, height: 420 }, hasTouch: true, isMobile: true });
const page = await context.newPage();
const states = [], phases = [], errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
page.on("websocket", (ws) => ws.on("framereceived", ({ payload }) => {
  try { const v = JSON.parse(String(payload)); if (v.type === "status") states.push({ at: Date.now(), ...v });
    else if (v.type === "error") errors.push({ at: Date.now(), message: v.message }); }
  catch { /* Retain page errors separately; this channel carries JSON status. */ }
}));
async function state() { return (await page.request.get(`${url}/api/state`)).json(); }
async function phase(name, work) {
  const p = { name, started_unix_ms: Date.now(), before: await state() };
  phases.push(p);
  await work();
  p.ended_unix_ms = Date.now(); p.after = await state();
}
async function hold(name, duration) {
  const button = page.getByRole("button", { name, exact: true });
  await button.scrollIntoViewIfNeeded();
  const box = await button.boundingBox();
  if (!box || !(await button.isEnabled())) throw new Error("Control unavailable: " + name);
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.waitForTimeout(300);
  const command = (await state()).control.command;
  if (!(command.vx_cm_s || command.yaw_rate_rad_s)) throw new Error("UI did not issue motion: " + name);
  await page.waitForTimeout(duration);
  await page.mouse.up();
}
async function arm() {
  await page.getByRole("button", { name: "Arm controls" }).click();
  const deadline = Date.now() + 3000;
  while (Date.now() < deadline) {
    if (await page.getByRole("button", { name: "Forward", exact: true }).isEnabled()) return;
    await page.waitForTimeout(50);
  }
  throw new Error("Browser arm acknowledgement missing: " + JSON.stringify(await state()));
}
async function ros(service) {
  execFileSync("docker", ["exec", manifest.container_name, "bash", "-c",
    `source /opt/ros/noetic/setup.bash && rosservice call /gazebo/${service}`], { timeout: 10000 });
}
let failure = null;
try {
  await page.goto(url);
  await page.getByLabel("Pairing code").fill(token);
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await page.getByAltText("Robot camera view").waitFor();
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  await page.getByRole("button", { name: "Arm controls" }).waitFor();
  if (!(await state()).control.ready) throw new Error("Real simulator not ready");
  await page.screenshot({ path: path.join(out, "phone-landscape-before.png"), fullPage: true });
  await arm();
  await phase("forward", () => hold("Forward", 8000));
  await phase("released", () => page.waitForTimeout(2000));
  await phase("reverse", () => hold("Reverse", 8000));
  await phase("left", () => hold("Turn left", 8000));
  await phase("right", () => hold("Turn right", 8000));
  await phase("stop", async () => {
    await page.getByRole("button", { name: "Disarm and stop" }).click();
    await page.waitForTimeout(2000);
  });
  await page.screenshot({ path: path.join(out, "phone-landscape-after.png"), fullPage: true });
  if ((await state()).control.armed) throw new Error("Stop did not disarm");
  await phase("pause_and_resume", async () => {
    await arm();
    await ros("pause_physics");
    await page.waitForTimeout(1500);
    const paused = await state();
    await ros("unpause_physics");
    await page.waitForTimeout(1500);
    if (paused.control.armed || (await state()).control.armed) throw new Error("Pause/recovery retained authority");
  });
  await phase("disconnect_and_reload", async () => {
    await arm();
    await page.reload();
    await page.waitForTimeout(2000);
    if ((await state()).control.armed) throw new Error("Reconnect automatically armed");
  });
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(100);
  await page.screenshot({ path: path.join(out, "desktop.png"), fullPage: true });
  await phase("sustained_monitor", () => page.waitForTimeout(20000));
  const final = await state();
  if (final.simulation.fault || !final.control.ready) throw new Error(JSON.stringify(final.simulation));
} catch (e) { failure = String(e); }
finally {
  try { await page.request.post(`${url}/api/stop`); } catch { /* Record primary failure. */ }
  await writeFile(path.join(out, "report.json"), JSON.stringify({
    scope: "Chromium landscape touch emulation on host; authored Gazebo scene; no physical phone/AI",
    base_url: url,
    image_id: manifest.image_id, failure, errors, phases, states,
  }, null, 2));
  await browser.close();
  await observerDone;
}
const unexpected = errors.filter(e => !phases.some(p =>
  ["pause_and_resume", "disconnect_and_reload"].includes(p.name) &&
  p.started_unix_ms <= e.at && e.at <= p.ended_unix_ms &&
  e.message === "Arm a new control session before driving."));
if (failure || unexpected.length) throw new Error(failure || JSON.stringify(unexpected));
