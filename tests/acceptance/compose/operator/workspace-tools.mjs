import { writeFile } from "node:fs/promises";
import { chromium, expect } from "../../../../web/node_modules/@playwright/test/index.mjs";
import { artifacts, button, credential, operator } from "../browser.mjs";
import { openWorkspaceTool } from "../../common/workspace-tools.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const report = { walks: [], findings: [] };
const code = credential("pairing-code.txt");

function inspectTools(group) {
  return group.evaluate(node => {
    const fits = element => {
      const rect = element.getBoundingClientRect();
      const y = rect.top + rect.height / 2;
      return rect.height >= 44 && [rect.left + 2, rect.right - 2].every(x =>
        element.contains(document.elementFromPoint(x, y)));
    };
    const select = node.querySelector("select");
    if (select?.getBoundingClientRect().width) {
      const style = getComputedStyle(select);
      const canvas = document.createElement("canvas").getContext("2d");
      canvas.font = style.font;
      const selected = select.selectedOptions[0].textContent;
      const textFits = canvas.measureText(selected).width <=
        select.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight) + 1;
      return { presentation: "select", selected, labels: [...select.options].map(o => o.label),
        visible: fits(select) && textFits };
    }
    const buttons = [...node.querySelectorAll("button")].map(element => ({
      label: element.textContent.trim(), visible: fits(element),
    }));
    return { presentation: "buttons", buttons, labels: buttons.map(entry => entry.label),
      visible: buttons.every(entry => entry.visible) };
  });
}

try {
  for (const viewport of [{ width: 900, height: 420 }, { width: 667, height: 375 }]) {
    const page = await browser.newPage({ viewport, hasTouch: true });
    const heading = name => page.getByRole("heading", { name, exact: true }).first();
    const group = name => page.locator(`.topbar .workspace-tabs[aria-label="${name} tools"]`);
    const openTool = (name, label) => openWorkspaceTool(group(name), label, { touch: true });
    const state = async () => (await page.request.get(operator + "/api/state")).json();
    const painted = () => page.evaluate(() => window.lastWorkspaceCameraFrame);
    await page.addInitScript(() => {
      window.lastWorkspaceCameraFrame = "";
      addEventListener("puppypi-camera-painted", event => {
        window.lastWorkspaceCameraFrame = event.detail.frame_id;
      });
    });
    const walk = { viewport, groups: [] };
    report.walks.push(walk);
    async function observe(name, labels, selected) {
      const controls = await inspectTools(group(name));
      walk.groups.push({ name, ...controls });
      if (!controls.visible || String(controls.labels) !== String(labels))
        report.findings.push({ viewport, name, ...controls });
      if (controls.presentation === "select" && selected)
        expect(controls.selected).toBe(selected);
      await expect(button(page, "STOP")).toBeInViewport();
      const label = selected.toLowerCase().replaceAll(" ", "-");
      await page.screenshot({ path: `${artifacts}/${viewport.width}-${label}-tools.png` });
    }

    await page.goto(operator);
    await page.getByLabel("Pairing code").fill(code);
    await button(page, "Open Field Console").tap();
    await button(page, "Observe").tap();
    await expect(page.getByRole("img", { name: "Robot camera view" })).toBeVisible();
    await expect.poll(painted).toBeTruthy();
    const first = await painted();
    await button(page, "Compare objects").tap();
    const observeLabels = ["Camera", "Track target", "Compare objects", "Phone camera"];
    await observe("Observe", observeLabels, "Compare objects");
    await openTool("Observe", "Phone camera");
    await observe("Observe", observeLabels, "Phone camera");
    await openTool("Observe", "Camera");
    await expect(button(page, "Register object")).toBeVisible();
    const notebook = page.locator(".observation-details");
    await notebook.getByText("Evidence notebook and activity", { exact: true }).tap();
    const upload = button(notebook, "Upload references");
    await upload.scrollIntoViewIfNeeded();
    await expect(upload).toBeInViewport();
    const emptyLibrary = async () => {
      const response = await page.request.get(operator + "/api/objects");
      expect(response.status()).toBe(200);
      return response.json();
    };
    const before = await emptyLibrary();
    expect(before).toEqual([]);
    const demo = await page.request.post(operator + "/api/demo", { headers: { Origin: operator } });
    walk.notebook = {
      text: await notebook.locator(".panel").first().innerText(),
      demoButtons: await button(notebook, "Load demo data").count(),
      demoResponse: { status: demo.status(), body: await demo.json() },
      objectsAfter: await emptyLibrary(),
    };
    expect(walk.notebook.demoResponse.status).toBe(409);
    expect(walk.notebook.objectsAfter).toEqual(before);
    if (/\bdemo\b/i.test(walk.notebook.text) || walk.notebook.demoButtons) {
      report.findings.push({ viewport, issue: "Synthetic fixtures advertised in the Gazebo notebook", ...walk.notebook });
    }
    await page.screenshot({ path: `${artifacts}/${viewport.width}-gazebo-notebook.png` });

    await button(page, "Missions").tap();
    await expect(heading("Missions")).toBeVisible();
    await openTool("Mission", "Checklists");
    await observe("Mission", ["Waypoints", "Station search", "Checklists"], "Checklists");
    await button(page, "Memory").tap();
    await expect(heading("Memory")).toBeVisible();
    await openTool("Memory", "Room memory");
    await observe("Memory", ["Library", "Room memory"], "Room memory");

    await page.evaluate(() => { window.lastWorkspaceCameraFrame = ""; });
    await button(page, "Drive").tap();
    await expect(page.getByRole("img", { name: "Robot camera view" })).toBeVisible();
    await expect.poll(async () => {
      const displayed = await painted();
      return !!displayed && displayed !== first;
    }).toBe(true);
    const last = await painted();
    expect(last.split(":")[0]).toBe(first.split(":")[0]);
    expect((await state()).control.armed).toBe(false);
    walk.camera = { first, last };
    await page.close();
  }
  expect(report.findings).toEqual([]);
} catch (error) {
  report.failure = String(error);
  throw error;
} finally {
  await writeFile(artifacts + "/workspace-tools.json", JSON.stringify(report, null, 2) + "\n");
  await browser.close();
}
