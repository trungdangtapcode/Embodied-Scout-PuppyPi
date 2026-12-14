import { expect, test, type Page } from "@playwright/test";
import vi from "../src/shared/locales/vi.json" with { type: "json" };

const endpoint = "/api/exploration/settings";
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const number = (page: Page, name: string) => page.getByRole("spinbutton", { name, exact: true });
const dialog = (page: Page) => page.getByRole("dialog", { name: "Exploration settings" });
const edit = (page: Page, name: string, value: string) => number(page, name).fill(value);
const section = (page: Page, name: string) =>
  dialog(page).getByRole("button", { name, exact: true }).click();

async function pair(page: Page) {
  await page.goto("/");
  await page.getByLabel("Pairing code").fill("synthetic-browser-test");
  await button(page, "Open Field Console").click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await button(page, "Drive").click();
}

async function open(page: Page) {
  await button(page, "Console settings").click();
  await button(page, "Exploration settings").click();
  await expect(dialog(page)).toBeVisible();
}

async function save(page: Page) {
  const reply = page.waitForResponse(
    (response) => response.url().endsWith(endpoint) && response.request().method() === "PUT",
  );
  await section(page, "Save changes");
  const response = await reply;
  expect(response.status()).toBe(200);
  await expect(dialog(page).getByText("Saved to Scout")).toBeVisible();
  return response.json();
}

async function restore(page: Page) {
  const current = await (await page.request.get(endpoint)).json();
  if (JSON.stringify(current.settings) !== JSON.stringify(current.defaults)) {
    const written = await page.request.put(endpoint, {
      data: {
        schema_version: current.schema_version,
        revision: current.revision,
        settings: current.defaults,
      },
    });
    expect(written.ok()).toBe(true);
  }
}

test("save a complete plan without starting a task, reopen, then explicitly restore defaults", async ({
  page,
}) => {
  await pair(page);
  await restore(page);
  const writes: string[] = [];
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname;
    // The Drive workspace reports passive camera and control health in the background.
    if (request.method() === "POST" && path === "/api/control-observations") return;
    if (request.method() !== "GET") writes.push(request.method() + " " + path);
  });
  await open(page);
  await expect(dialog(page).getByText(/VLA is off on this host/)).toBeVisible();
  await edit(page, "Max VLA loops", "84");
  await edit(page, "Loops per target", "22");
  await edit(page, "Inference rate limit", "1.5");
  await edit(page, "Run time limit", "10");
  await expect(page.getByLabel("Effective call limit")).toContainText("15 / 84");
  await expect(dialog(page).getByText(/Time and rate cap/)).toBeVisible();
  await dialog(page).locator("summary").click();
  await page.getByLabel("Preferred model").selectOption("minicpm-robottrack");
  await page.getByLabel("Keep frame history").uncheck();
  await edit(page, "Retries per target", "0");
  await section(page, "Mission");
  await edit(page, "Coverage goal", "86");
  await edit(page, "Frontier limit", "9");
  await edit(page, "Time without progress", "5");
  await page.getByLabel("Return to start after mapping").uncheck();
  await section(page, "Mapping");
  await edit(page, "Map stream rate", "2.5");
  await edit(page, "Save map every", "16");
  await section(page, "Team");
  await edit(page, "Robot limit", "3");
  await page.getByLabel("Share one map").uncheck();
  const team = page.getByLabel("Plan for multiple robots");
  await team.uncheck();
  await expect(number(page, "Robot limit")).toBeDisabled();
  await team.check();
  await expect(number(page, "Robot limit")).toHaveValue("3");
  const saved = await save(page);
  expect(saved.settings).toEqual({
    exploration: {
      max_duration_s: 10,
      target_coverage: 0.86,
      max_frontiers: 9,
      max_no_progress_s: 5,
      return_to_origin: false,
    },
    vla: {
      model: "minicpm-robottrack",
      max_loops: 84,
      max_loops_per_target: 22,
      inference_hz: 1.5,
      preserve_history: false,
      max_retries: 0,
    },
    mapping: { backend: "artdeco", stream_hz: 2.5, auto_save_interval_s: 16 },
    multi_agent: { enabled: true, max_agents: 3, shared_map: false },
  });
  expect(writes).toEqual(["PUT " + endpoint]);
  expect((await (await page.request.get("/api/state")).json()).control.armed).toBe(false);
  await page.reload();
  await open(page);
  await expect(number(page, "Max VLA loops")).toHaveValue("84");
  await section(page, "Mission");
  await expect(number(page, "Coverage goal")).toHaveValue("86");
  await section(page, "Reset defaults");
  await expect(number(page, "Coverage goal")).toHaveValue("95");
  expect((await (await page.request.get(endpoint)).json()).settings).toEqual(saved.settings);
  expect((await save(page)).settings).toEqual(saved.defaults);
});

test("bad input survives section switches and Escape protects an unsaved draft", async ({
  page,
}) => {
  await pair(page);
  await open(page);
  const saveButton = button(page, "Save changes");
  for (const value of ["", "0", "-1", "7.5", "100001"]) {
    await edit(page, "Max VLA loops", value);
    await expect(saveButton).toBeDisabled();
    await expect(number(page, "Max VLA loops")).toHaveAttribute("aria-invalid", "true");
  }
  await section(page, "Mission");
  await expect(saveButton).toBeDisabled();
  await section(page, "VLA limits");
  await expect(number(page, "Max VLA loops")).toHaveValue("100001");
  await edit(page, "Max VLA loops", "3");
  await expect(page.getByLabel("Effective call limit")).toContainText("3 / 3");
  await expect(dialog(page).getByText(/Total loop budget/)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(button(page, "Keep editing")).toBeFocused();
  await button(page, "Keep editing").click();
  await expect(number(page, "Max VLA loops")).toHaveValue("3");
  await section(page, "Close");
  await button(page, "Discard").click();
  await expect(button(page, "Exploration settings")).toBeFocused();
  await button(page, "Exploration settings").click();
  await expect(number(page, "Max VLA loops")).not.toHaveValue("3");
  await expect(number(page, "Max VLA loops")).toBeVisible();
});

test("stale tab cannot overwrite newer host settings", async ({ page }) => {
  await pair(page);
  await restore(page);
  await open(page);
  await edit(page, "Max VLA loops", "63");
  const second = await page.context().newPage();
  await second.goto("/");
  await open(second);
  await edit(second, "Max VLA loops", "71");
  await save(second);
  await section(page, "Save changes");
  await expect(dialog(page).getByRole("alert")).toContainText("Scout has a newer version");
  await expect(number(page, "Max VLA loops")).toHaveValue("63");
  await section(page, "Discard & reload");
  await expect(number(page, "Max VLA loops")).toHaveValue("71");
  await section(page, "Reset defaults");
  await save(page);
  await second.close();
});

test("read outage, interrupted write, slow retry and duplicate submit retain a single draft", async ({
  page,
}) => {
  await pair(page);
  await restore(page);
  await page.route(endpoint, (route) => route.abort(), { times: 1 });
  await open(page);
  await expect(dialog(page).getByRole("alert")).toContainText("Could not load");
  await section(page, "Retry");
  await edit(page, "Max VLA loops", "61");
  await page.route(endpoint, (route) => route.abort(), { times: 1 });
  await section(page, "Save changes");
  await expect(dialog(page).getByRole("alert")).toContainText("Save not confirmed");
  await expect(number(page, "Max VLA loops")).toHaveValue("61");
  let writes = 0;
  let resume!: () => void;
  const gate = new Promise<void>((resolve) => {
    resume = resolve;
  });
  await page.route(endpoint, async (route) => {
    if (route.request().method() === "PUT") {
      writes++;
      await gate;
    }
    await route.continue();
  });
  try {
    await section(page, "Save changes");
    await expect(dialog(page).getByText("Saving…")).toBeVisible();
    await expect(button(page, "Save changes")).toBeDisabled();
    await expect(number(page, "Max VLA loops")).toBeDisabled();
    await page.keyboard.press("Escape");
    await expect(dialog(page)).toBeVisible();
    await page.keyboard.press("Enter");
    await expect.poll(() => writes).toBe(1);
  } finally {
    resume();
  }
  await expect(dialog(page).getByText("Saved to Scout")).toBeVisible();
  expect(writes).toBe(1);
  await restore(page);
});

test("a committed write with a lost response cannot silently overwrite another save", async ({
  page,
}) => {
  await pair(page);
  await restore(page);
  await open(page);
  await edit(page, "Max VLA loops", "52");
  const before = (await (await page.request.get(endpoint)).json()).revision;
  await page.route(
    endpoint,
    async (route) => {
      const saved = await route.fetch();
      expect(saved.status()).toBe(200);
      await route.abort();
    },
    { times: 1 },
  );
  await section(page, "Save changes");
  await expect(dialog(page).getByRole("alert")).toContainText("Save not confirmed");
  const committed = await (await page.request.get(endpoint)).json();
  expect(committed.revision).toBe(before + 1);
  expect(committed.settings.vla.max_loops).toBe(52);
  await edit(page, "Max VLA loops", "32");
  await section(page, "Save changes");
  await expect(dialog(page).getByRole("alert")).toContainText("Reloading replaces");
  await expect(number(page, "Max VLA loops")).toHaveValue("32");
  await section(page, "Discard & reload");
  await expect(number(page, "Max VLA loops")).toHaveValue("52");
  expect((await (await page.request.get(endpoint)).json()).revision).toBe(committed.revision);
  await restore(page);
});

test("keyboard editing, invalid collapsed preferences and shell Back preserve unsaved input", async ({
  page,
}) => {
  // Chromium bridge fixture, not an Android device test.
  await page.addInitScript(() => {
    Object.assign(window, {
      ScoutNavigation: {
        postMessage(raw: string) {
          if (JSON.parse(raw).type === "hello")
            queueMicrotask(() =>
              window.dispatchEvent(
                new CustomEvent("scout-native-ready", { detail: { generation: "explore" } }),
              ),
            );
        },
      },
    });
  });
  const back = (id: number) =>
    page.evaluate((id) => {
      window.dispatchEvent(new Event("blur"));
      window.dispatchEvent(
        new CustomEvent("scout-native-back", { detail: { generation: "explore", id } }),
      );
    }, id);
  await pair(page);
  await restore(page);
  await open(page);
  const rate = number(page, "Inference rate limit");
  await rate.focus();
  await rate.press("Control+a");
  await rate.pressSequentially("0.7");
  await expect(rate).toHaveValue("0.7");
  await section(page, "Mapping");
  const stream = number(page, "Map stream rate");
  await stream.selectText();
  await stream.pressSequentially("0.05");
  await expect(stream).toHaveValue("0.05");
  await section(page, "VLA limits");
  await dialog(page).locator("summary").click();
  await edit(page, "Retries per target", "100");
  await section(page, "Team");
  await expect(button(page, "Save changes")).toBeDisabled();
  await section(page, "VLA limits");
  await expect(number(page, "Retries per target")).toHaveValue("100");
  await edit(page, "Retries per target", "2");
  await expect(number(page, "Retries per target")).toBeVisible();
  await back(1);
  await expect(button(page, "Keep editing")).toBeFocused();
  await back(2);
  await expect(button(page, "Keep editing")).toHaveCount(0);
  await expect(rate).toHaveValue("0.7");
  await rate.press("Enter");
  await expect(dialog(page).getByText("Saved to Scout")).toBeVisible();
  await back(3);
  await expect(button(page, "Exploration settings")).toBeFocused();
  await back(4);
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect((await (await page.request.get("/api/state")).json()).control.armed).toBe(false);
  await restore(page);
});

const viewports = [
  { width: 1240, height: 820 },
  { width: 900, height: 420 },
  { width: 667, height: 375 },
  { width: 390, height: 844 },
];

for (const viewport of viewports) {
  test(`all settings fit and remain reachable in English and Vietnamese at ${viewport.width} × ${viewport.height}`, async ({
    page,
  }) => {
    await page.setViewportSize(viewport);
    await pair(page);
    await restore(page);
    await button(page, "Console settings").click();
    for (const locale of ["en", "vi"]) {
      if (locale === "vi")
        await page.getByRole("combobox", { name: "Language" }).selectOption("vi");
      const text = (key: keyof typeof vi) => (locale === "vi" ? vi[key] : key);
      await button(page, text("Exploration settings")).click();
      const screen = page.getByRole("dialog", { name: text("Exploration settings") });
      await expect(number(page, text("Max VLA loops"))).toBeVisible();
      for (const name of ["VLA limits", "Mission", "Mapping", "Team"] as const) {
        await screen.getByRole("button", { name: text(name), exact: true }).click();
        const mainInputs = screen.locator(".explore-pane input:visible");
        await expect(mainInputs).toHaveCount(
          { "VLA limits": 4, Mission: 4, Mapping: 2, Team: 3 }[name],
        );
        for (const field of await mainInputs.all())
          await expect(field).toBeInViewport({ ratio: 1, timeout: 1200 });
        if (name === "VLA limits") await screen.locator("summary").click();
        await expect(screen.locator(".explore-footer")).toBeInViewport({ ratio: 1 });
        const errors = await screen.evaluate((container) => {
          const issues: string[] = [];
          const pane = container.querySelector(".explore-pane")!;
          const footer = container.querySelector(".explore-footer")!.getBoundingClientRect();
          const box = pane.getBoundingClientRect();
          for (const part of [
            container,
            pane,
            ...container.querySelectorAll(".explore-index,.explore-footer,.explore-row"),
          ]) {
            if (part.scrollWidth > part.clientWidth + 1) issues.push("overflow " + part.className);
          }
          for (const el of container.querySelectorAll<HTMLElement>(
            "input, button, select, summary",
          )) {
            el.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "instant" });
            const r = el.getBoundingClientRect();
            const label = el.getAttribute("aria-label") || el.textContent;
            if (r.width < 44 || r.height < 44)
              issues.push("small " + label + " " + r.width + "×" + r.height);
            if (r.x < 0 || r.y < 0 || r.bottom > innerHeight || r.right > innerWidth)
              issues.push("outside viewport " + label);
            if (pane.contains(el) && (r.y < box.y - 1 || r.bottom > footer.y + 1))
              issues.push("outside scroll pane " + label);
            const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
            if (!el.contains(hit)) issues.push("obscured " + label + " by " + hit?.tagName);
          }
          return issues;
        });
        expect(errors, locale + " " + name).toEqual([]);
      }
      await button(page, text("VLA limits")).click();
      await edit(page, text("Max VLA loops"), "80");
      if (viewport.width === 390) {
        // A resized viewport approximates keyboard space, not an on-device keyboard.
        await page.setViewportSize({ width: 390, height: 433 });
        await number(page, text("Run time limit")).focus();
        await number(page, text("Run time limit")).scrollIntoViewIfNeeded();
        await expect(number(page, text("Run time limit"))).toBeInViewport({ ratio: 1 });
        await expect(button(page, text("Save changes"))).toBeInViewport({ ratio: 1 });
        await page.setViewportSize(viewport);
      }
      await screen.getByRole("button", { name: text("Close"), exact: true }).click();
      await expect(button(page, text("Keep editing"))).toBeInViewport({ ratio: 1 });
      await button(page, text("Discard")).click();
      await expect(button(page, text("Exploration settings"))).toBeFocused();
    }
  });
}
