import { writeFile } from "node:fs/promises";
import { expect, artifacts, button, credential, launchBrowser, openWorkspaceTool, operatorUrl } from "../../support/browser.mjs";

const browser = await launchBrowser(process.argv[2] ?? "chromium");
const result = {
  browser: { engine: browser.browserType().name(), version: browser.version(), hasTouch: true },
  walks: [],
  findings: [],
};
const save = () => writeFile(artifacts + "/landscape-results.json", JSON.stringify(result, null, 2) + "\n");
const robotUrl = operatorUrl + "/robots/alpha";
const robotApi = operatorUrl + "/api/robots/alpha";
const code = credential("scout", "pairing-code.txt");
const toolNames = {
  "Observe tools": ["Camera", "Track target", "Compare objects", "Phone camera"],
  "Mission tools": ["Waypoints", "Station search", "Checklists"],
  "Memory tools": ["Library", "Room memory"],
};
function requireObserved(label, passed, details) {
  if (!passed) result.findings.push({ label, details });
}
async function bounds(locator, measureImage = false) {
  return locator.evaluate((node, measureImage) => {
    const { x, y, width, height } = node.getBoundingClientRect();
    const hit = document.elementFromPoint(x + width / 2, y + height / 2);
    const scrollOwners = [];
    for (let p = node.parentElement; p; p = p.parentElement) {
      const style = getComputedStyle(p);
      if (/(auto|scroll)/.test(style.overflowY) && p.scrollHeight > p.clientHeight + 1)
        scrollOwners.push({ element: p.className || p.tagName, offset: p.scrollTop });
    }
    const box = {
      x, y, width, height, hit: !!hit && node.contains(hit), scrollOwners,
      fits: x >= -1 && y >= -1 && x + width <= innerWidth + 1 && y + height <= innerHeight + 1,
    };
    if (!measureImage) return box;
    const natural = [node.naturalWidth, node.naturalHeight];
    const scale = natural.every(value => value > 0)
      ? Math.min(width / natural[0], height / natural[1]) : 0;
    return {
      ...box, natural, objectFit: getComputedStyle(node).objectFit,
      contained: natural.map(value => Math.round(value * scale)),
    };
  }, measureImage);
}
async function cameraBounds(image) {
  let snapshot;
  let undecodedSamples = 0;
  await expect.poll(async () => {
    // A new live JPEG can replace the current one between browser calls.
    snapshot = await bounds(image, true);
    const decoded = snapshot.natural.every(value => value > 0);
    if (!decoded) undecodedSamples++;
    return decoded;
  }).toBe(true);
  return { ...snapshot, undecodedSamples };
}

function selectedTextBounds(select) {
  return select.evaluate(node => {
    const style = getComputedStyle(node);
    const text = node.selectedOptions[0].textContent.trim();
    const canvas = document.createElement("canvas").getContext("2d");
    canvas.font = style.font;
    return { text, width: canvas.measureText(text).width,
      available: node.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight) };
  });
}

async function walk(viewport) {
  const context = await browser.newContext({ viewport, hasTouch: true });
  await context.addInitScript(() => window.addEventListener("puppypi-camera-painted", e => {
    window.scoutPaintedFrame = e.detail.frame_id;
  }));
  const page = await context.newPage();
  page.setDefaultTimeout(6000);
  page.setDefaultNavigationTimeout(10000);
  const observations = { viewport, views: [], toolNavigation: [] };
  result.walks.push(observations);
  const camera = () => page.getByAltText("Robot camera view");
  const width = viewport.width;
  const shot = label => page.screenshot({ path: artifacts + "/" + width + "-" + label + ".png" });
  const open = name => openWorkspaceTool(page, name, { touch: true });
  const sdkCount = state => state.simulation.backend_status.latest_sdk_target.command_count;
  const state = async () => (await context.request.get(robotApi + "/state")).json();
  let releaseImage;
  let step = "pair and select Alpha";
  async function inspectToolNavigation(name) {
    const group = page.locator(`.topbar .workspace-tabs[aria-label="${name}"]`);
    const select = group.getByRole("combobox", { name });
    if (await select.isVisible()) {
      const rect = await bounds(select);
      const labels = await select.getByRole("option").allTextContents();
      const selected = await selectedTextBounds(select);
      observations.toolNavigation.push({ name, rect, labels, selected });
      requireObserved(width + " " + name + " picker fits with all tools", rect.fits && rect.hit && rect.height >= 44
        && selected.width <= selected.available + 1
        && JSON.stringify(labels) === JSON.stringify(toolNames[name]), { rect, labels, selected });
    } else {
      const buttons = await group.evaluate(node => {
        return [...node.querySelectorAll("button")].map(button => {
          const rect = button.getBoundingClientRect();
          const y = rect.top + rect.height / 2;
          return {
            name: button.textContent.trim(), x: rect.x, width: rect.width,
            visible: rect.height >= 44 && [rect.left + 2, rect.right - 2]
              .every(x => button.contains(document.elementFromPoint(x, y))),
          };
        });
      });
      observations.toolNavigation.push({ name, buttons });
      requireObserved(width + " " + name + " labels fit in the bar", buttons.length === toolNames[name].length
        && buttons.every(item => item.visible), buttons);
    }
  }
  async function view(name, action, image) {
    const stop = await bounds(button(page, "STOP"));
    requireObserved(width + " " + name + " global Stop", stop.fits && stop.hit && stop.width >= 44 && stop.height >= 44, stop);
    const rect = action && await bounds(action);
    const data = { name, stop, action: rect, image: image && await cameraBounds(image) };
    const workspace = await page.locator(".native-console > .workspace").boundingBox();
    requireObserved(width + " " + name + " workspace within viewport",
      !!workspace && workspace.x + workspace.width <= width + 1, workspace);
    const title = await page.locator(".instrument-title").evaluate(node => ({
      width: node.clientWidth, textWidth: node.scrollWidth,
    }));
    requireObserved(width + " " + name + " title fits its slot", title.width >= title.textWidth, title);
    if (data.image) requireObserved(width + " " + name + " complete decoded image",
      data.image.fits && data.image.contained.every(value => value > 0) &&
      (data.image.objectFit === "contain" ||
       Math.abs(data.image.width / data.image.height - data.image.natural[0] / data.image.natural[1]) < 0.02),
      data.image);
    observations.views.push(data);
    await save();
    return rect;
  }
  try {
    await page.goto(operatorUrl);
    await page.getByLabel("Pairing code").fill(code);
    await open("Open Field Console");
    await page.getByRole("combobox", { name: "Select robot" }).selectOption("alpha");
    await page.waitForURL(robotUrl);
    await open("Drive");
    await expect(button(page, "Arm controls")).toBeEnabled();
    const initial = await state();
    const source = initial.camera.frame_id.split(":")[0];
    const arm = await view("Drive", button(page, "Arm controls"), camera());
    requireObserved("Drive Arm fits and responds to touch", arm.fits && arm.hit && arm.width >= 44 && arm.height >= 44, arm);
    const fleetPicker = page.getByRole("combobox", { name: "Select robot" });
    await page.evaluate(() => document.fonts.ready.then(() => undefined));
    const picker = await bounds(fleetPicker);
    const selectedRobot = await selectedTextBounds(fleetPicker);
    observations.fleetPicker = { rect: picker, selected: selectedRobot };
    requireObserved(width + " Drive selected robot label fits", picker.fits && picker.hit && picker.height >= 44 &&
      selectedRobot.width <= selectedRobot.available + 1, observations.fleetPicker);
    await shot("drive");

    step = "open Source with the keyboard and return to the trigger";
    const sourceButton = button(page, "Source");
    await sourceButton.focus();
    await page.keyboard.press("Enter");
    const dialog = page.getByRole("dialog", { name: "Source and implementation" });
    await expect(dialog).toBeVisible();
    const sourceDialog = await bounds(dialog);
    requireObserved("Source dialog fits viewport", sourceDialog.fits, sourceDialog);
    await page.keyboard.press("Escape");
    await expect(dialog).toHaveCount(0);
    requireObserved("Source focus restored", await sourceButton.evaluate(node => document.activeElement === node), {});

    step = "capture actual Gazebo pixels and walk Observe tools";
    await open("Observe");
    await expect(page.getByText("Ready to observe", { exact: true })).toBeVisible();
    const captureAction = button(page, "Capture");
    await view("Observe · Camera", captureAction, camera());
    const captureReply = page.waitForResponse(r => r.url() === robotApi + "/captures" && r.request().method() === "POST");
    await captureAction.tap();
    const capturedResponse = await captureReply;
    expect(capturedResponse.status()).toBe(201);
    const capture = await capturedResponse.json();
    expect(capture.frame_id.split(":")[0]).toBe(source);
    observations.capture = capture;
    await shot("observe");
    await open("Track target");
    await expect(page.getByText(/Tracking is disabled on this host/)).toBeVisible();
    await view("Observe · Track target", button(page, "Camera"));
    await open("Camera");
    await open("Compare objects");
    await expect(page.getByText(/Learned vision is disabled/)).toBeVisible();
    await inspectToolNavigation("Observe tools");
    await view("Observe · Compare objects");
    await open("Phone camera");
    await expect(page.getByText("Waiting for an external camera frame")).toBeVisible();
    const share = button(page, "Share this phone camera");
    const shareBeforeScroll = await view("Observe · Phone camera", share);
    await shot("phone-camera");
    await share.scrollIntoViewIfNeeded();
    const sharePosition = await bounds(share);
    requireObserved(width + " Phone camera Share can be reached", sharePosition.fits && sharePosition.hit,
      { before: shareBeforeScroll, after: sharePosition });
    await open("Camera");

    step = "reach the three Missions tools and the two Memory tools";
    await open("Missions");
    await inspectToolNavigation("Mission tools");
    await open("Waypoints");
    await expect(page.getByText("Worker unavailable", { exact: true })).toBeVisible();
    await view("Missions · Waypoints", undefined, camera());
    await open("Station search");
    await expect(page.getByText("Station search prerequisites")).toBeVisible();
    await view("Missions · Station search", undefined, camera());
    await shot("station-search");
    const priorStop = (await state()).control.last_ack_at;
    const stopReply = page.waitForResponse(r => r.url() === robotApi + "/stop" && r.request().method() === "POST");
    if (width === 900) {
      const stop = button(page, "STOP");
      await stop.hover();
      await page.mouse.down();
      try {
        const pressed = await bounds(stop);
        requireObserved("900 held Stop keeps its touch area", pressed.fits && pressed.hit && pressed.height >= 44, pressed);
        observations.pressedStop = pressed;
      } finally {
        await page.mouse.up();
      }
    } else {
      await open("STOP");
    }
    expect((await stopReply).status()).toBe(200);
    await expect.poll(async () => {
      const control = (await state()).control;
      return control.stop_acknowledged && control.last_ack_at && control.last_ack_at !== priorStop;
    }).toBe(true);
    observations.stationSearchStop = true;
    await open("Checklists");
    await expect(page.getByRole("heading", { name: "Checklist assessment" })).toBeVisible();
    await view("Missions · Checklists", button(page, "Create new"));
    await open("Memory");
    await inspectToolNavigation("Memory tools");
    await open("Library");
    await expect(button(page, "Upload references")).toBeVisible();
    await view("Memory · Library", button(page, "Upload references"));
    await open("Room memory");
    await expect(page.getByRole("heading", { name: "Room memory", exact: true })).toBeVisible();
    await view("Memory · Room memory", button(page, "Refresh memory"), camera());
    await shot("room-memory");

    step = "replay the exact camera capture and reach its lower actions";
    await open("Replay");
    await page.getByRole("button").filter({ hasText: /^Capture/ }).first().tap();
    const replayImage = page.getByAltText("Recorded source frame");
    expect(await replayImage.getAttribute("data-source-url")).toContain(capture.id);
    const exportAction = page.getByRole("link", { name: "Export metadata" });
    await view("Replay", exportAction, replayImage);
    await shot("replay");
    await exportAction.scrollIntoViewIfNeeded();
    const exportBounds = await bounds(exportAction);
    requireObserved("Replay export reachable in its own pane", exportBounds.hit && exportBounds.fits, exportBounds);
    observations.exportAfterScroll = exportBounds;

    step = "reload Drive with its real JPEG response delayed";
    await open("Drive");
    const held = new Promise(resolve => { releaseImage = resolve; });
    let fetchedImage = false;
    await page.route("**/api/robots/alpha/frame.jpg?*", async route => {
      const response = await route.fetch();
      if (response.status() === 200) fetchedImage = true;
      await held;
      await route.fulfill({ response }).catch(() => {});
    });
    await page.reload({ waitUntil: "domcontentloaded" });
    await open("Drive");
    await expect.poll(() => fetchedImage).toBe(true);
    await expect(button(page, "Arm controls")).toBeDisabled();
    await shot("waiting-for-image");
    releaseImage();
    await expect(button(page, "Arm controls")).toBeEnabled();
    await expect.poll(async () => {
      const id = await page.evaluate(() => window.scoutPaintedFrame);
      return id?.split(":")[0];
    }).toBe(source);
    const final = await state();
    expect(final.control.armed).toBe(false);
    expect(sdkCount(final)).toBe(sdkCount(initial));

    if (width === 667) {
      step = "keep Missions usable in the older tab after selecting another robot";
      const spectator = await context.newPage();
      spectator.setDefaultTimeout(6000);
      await spectator.goto(robotUrl);
      await button(spectator, "Missions").tap();
      await openWorkspaceTool(spectator, "Station search", { touch: true });
      await page.getByRole("combobox", { name: "Select robot" }).selectOption("bravo");
      await page.waitForURL(operatorUrl + "/robots/bravo");
      await expect(spectator.getByText("Another tab selected a different robot.")).toBeVisible();
      const stop = await bounds(button(spectator, "STOP"));
      const retry = await bounds(button(spectator, "Select this robot"));
      const picker = await bounds(spectator.getByRole("combobox", { name: "Select robot" }));
      const feedback = await bounds(spectator.getByText("Another tab selected a different robot."));
      requireObserved("667 Mission view with revoked selection keeps Stop available", stop.fits && stop.hit, stop);
      requireObserved("667 Fleet can acknowledge the revoked selection", retry.fits && retry.hit, retry);
      requireObserved("667 Fleet picker stays above its notice after a switch",
        picker.fits && picker.hit && feedback.fits && feedback.y >= picker.y + picker.height, { picker, feedback });
      observations.oldTab = { stop, retry, picker, feedback };
      await spectator.screenshot({ path: artifacts + "/667-old-mission-tab.png" });
      await button(spectator, "Select this robot").tap();
      await expect(spectator.getByText("Another tab selected a different robot.")).toHaveCount(0);
      await button(spectator, "Drive").tap();
      await expect(button(spectator, "Arm controls")).toBeEnabled();
      expect((await state()).control.armed).toBe(false);
    }
    observations.completed = true;
    await save();
  } catch (error) {
    observations.failure = { step, message: String(error) };
    await shot("first-failure").catch(() => {});
    await save();
  } finally {
    releaseImage?.();
    await context.close();
  }
}

try {
  await walk({ width: 900, height: 420 });
  await walk({ width: 667, height: 375 });
  await walk({ width: 1024, height: 576 });
  await walk({ width: 1280, height: 720 });
  expect(result.walks.filter(walk => !walk.completed).map(walk => walk.failure)).toEqual([]);
  expect(result.findings).toEqual([]);
} finally {
  await browser.close();
}
