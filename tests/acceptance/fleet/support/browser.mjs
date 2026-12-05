import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { chromium, expect, firefox, request } from "../../../../web/node_modules/@playwright/test/index.mjs";

export { chromium, expect, request };
export { openWorkspaceTool } from "../../common/workspace-tools.mjs";

export function launchBrowser(engine) {
  switch (engine) {
    case "chromium":
      return chromium.launch({ args: ["--disable-gpu"] });
    case "firefox":
      return firefox.launch({ firefoxUserPrefs: { "gfx.webrender.software": true } });
    default:
      throw new Error(`Unknown Fleet browser engine: ${engine}`);
  }
}

export const env = process.env;
export const artifacts = env.SCOUT_FLEET_ARTIFACTS;
export const operatorUrl = "http://127.0.0.1:" + env.SCOUT_OPERATOR_PORT;
export const adminUrl = "http://127.0.0.1:" + env.SCOUT_ADMIN_PORT;
const compose = JSON.parse(readFileSync(join(artifacts, "scout-compose-args.json"), "utf8"));
export const fleetComposeArgs = (...args) => [...compose, ...args];
export const credential = (service, name) => execFileSync(
  "docker", fleetComposeArgs("exec", "-T", service, "cat", "/run/scout/" + name),
  { encoding: "utf8" },
).trim();
export const button = (scope, name) => scope.getByRole("button", { name, exact: true });

export async function copyDriveError(page, options) {
  await button(page, "Copy error").click(options);
  await expect(button(page, "Copied")).toBeVisible(options);
  return page.evaluate(() => navigator.clipboard.readText());
}

export async function holdResponse(page, url) {
  let received;
  let fetchError;
  const { promise: gate, resolve: release } = Promise.withResolvers();
  const { promise: finished, resolve: finish } = Promise.withResolvers();
  await page.route(url, async route => {
    try {
      const response = await route.fetch();
      received = { status: response.status(), body: await response.json() };
      await gate;
      await route.fulfill({ response });
      finish("released");
    } catch (error) {
      if (!received) fetchError = error;
      finish(String(error));
    }
  }, { times: 1 });
  return {
    async received() {
      await expect.poll(() => received ?? fetchError, { timeout: 10000 }).toBeTruthy();
      if (fetchError) throw fetchError;
      return received;
    },
    release,
    finished,
  };
}

export const sourceImagePoints = (svg, points) =>
  svg.evaluate((node, positions) => positions.map(([x, y]) => {
    const { width, height } = node.viewBox.baseVal;
    const screen = new DOMPoint(x * width, y * height).matrixTransform(node.getScreenCTM());
    return [screen.x, screen.y];
  }), points);
