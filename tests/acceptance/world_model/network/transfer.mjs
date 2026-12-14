import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { expect } from "../../../../web/node_modules/@playwright/test/index.mjs";

/** A response-delay sensitivity test. No HTTP bodies, IDs or capture
 * timestamps are read from the historical operator's session.
 */
function transferTimes(path) {
  const bytes = readFileSync(path);
  const observations = JSON.parse(bytes).client_observations;
  const times = observations.map((row) => row.image_transfer_ms)
    .filter((ms) => Number.isFinite(ms) && ms > 0)
    .sort((a, b) => a - b);
  if (times.length < 2) throw Error("Missing camera transfer observations");
  const center = (times.length - 1) / 2;
  const baseline = (times[Math.floor(center)] + times[Math.ceil(center)]) / 2;
  if (times.at(-1) <= baseline) throw Error("Distinct transfer durations required");
  return { sha256: createHash("sha256").update(bytes).digest("hex"),
    samples: times.length, median_ms: baseline, maximum_ms: times.at(-1) };
}

export async function measureTransfers(page, url, exportPath, evidence) {
  const source = transferTimes(exportPath);
  const link = await page.context().newCDPSession(page);
  const changes = [];
  const requests = new Map();
  const applied = new Map();
  const pattern = url + "/api/frame.jpg";
  link.on("Network.requestWillBeSent", ({ requestId, request, timestamp }) => {
    if (request.url.startsWith(pattern + "?")) requests.set(requestId, { sent: timestamp });
  });
  link.on("Network.requestWillBeSentExtraInfo", ({ requestId, appliedNetworkConditionsId }) => {
    if (appliedNetworkConditionsId) applied.set(requestId, appliedNetworkConditionsId);
  });
  link.on("Network.responseReceived", ({ requestId, response, timestamp }) => {
    const row = requests.get(requestId);
    if (!row) return;
    row.status = response.status;
    row.mime = response.mimeType;
    row.headers_ms = (timestamp - row.sent) * 1000;
  });
  link.on("Network.loadingFinished", ({ requestId, timestamp }) => {
    const row = requests.get(requestId);
    if (row) row.elapsed_ms = (timestamp - row.sent) * 1000;
  });
  await link.send("Network.enable");
  const change = async (phase, latency) => {
    const { ruleIds } = await link.send("Network.emulateNetworkConditionsByRule", {
      offline: false,
      matchedNetworkConditions: [{ urlPattern: pattern + "*", latency,
        downloadThroughput: -1, uploadThroughput: -1 }],
    });
    expect(ruleIds).toHaveLength(1);
    changes.push({ at: Date.now(), phase, latency, rule: ruleIds[0] });
  };
  const samples = () => Array.from(requests, ([id, row]) => ({ ...row, rule: applied.get(id) }));
  await change("normal", source.median_ms);
  return {
    async stall() {
      if (changes.length === 1) await change("stall", source.maximum_ms);
    },
    async restore() {
      if (changes.at(-1).phase === "stall") await change("restored", source.median_ms);
    },
    verify() {
      expect(changes.map((c) => c.phase)).toEqual(["normal", "stall", "restored"]);
      for (const phase of changes) {
        const affected = samples().filter((r) => r.rule === phase.rule && r.status === 200 &&
          r.mime === "image/jpeg" && r.elapsed_ms >= phase.latency * 0.95);
        expect(affected.length, phase.phase + " JPEG network timing").toBeGreaterThan(0);
      }
    },
    async close() {
      evidence("camera-stall", { source, changes, requests: samples() });
      await link.detach();
    },
  };
}
