import { spawn } from "node:child_process";
import { appendFileSync, readFileSync } from "node:fs";
import { createInterface } from "node:readline";
import { once } from "node:events";
import { basename } from "node:path";
import { setTimeout as wait } from "node:timers/promises";

// Use the existing read-only ROS observer. Its callbacks are independent of
// the camera poll cadence, the delayed browser and the RGB-only GPU mapper.
export async function observeBody(runDir, log) {
  const { container_name: name } = JSON.parse(readFileSync(runDir + "/manifest.json", "utf8"));
  if (name !== "puppypi-gazebo-" + basename(runDir)) throw Error("Unexpected Gazebo owner");
  const script = readFileSync(new URL("../fleet/operator/drive/probes/gazebo-pose-probe.py", import.meta.url), "utf8");
  const proc = spawn("docker", ["exec", "-i", name, "bash", "-c",
    'source /opt/ros/noetic/setup.bash && exec python3 -u -c "$1"', "body-pose", script]);
  const exited = once(proc, "close");
  const samples = [];
  proc.stderr.on("data", (chunk) => appendFileSync(log + ".stderr", chunk));
  createInterface({ input: proc.stdout }).on("line", (line) => {
    const { pose, received_unix_ns, source, model } = JSON.parse(line);
    if (source !== "gazebo_model_states_world_diagnostic_only" || model !== "puppy") return;
    const sample = { body_at: received_unix_ns / 1e6, pose };
    samples.push(sample);
    appendFileSync(log, JSON.stringify(sample) + "\n");
  });
  for (let i = 0; i < 80 && !samples.length && proc.exitCode == null; i++) await wait(100);
  if (!samples.length) {
    proc.stdin.end();
    throw Error("No independent Gazebo position samples");
  }
  return {
    samples,
    close: async () => {
      proc.stdin.end();
      const [code] = await exited;
      if (code) throw Error("Gazebo pose observer failed: " + code);
    },
  };
}

export function measurePage() {
  window.painted = [];
  window.controls = [];
  window.gestures = [];
  for (const type of ["pointerdown", "pointerup", "pointercancel", "lostpointercapture"]) {
    document.addEventListener(type, (event) => {
      const key = event.target.closest(".dpad button");
      if (key) window.gestures.push({ at: Date.now(), type, name: key.getAttribute("aria-label") });
    }, true);
  }
  let previous;
  addEventListener("puppypi-camera-painted", (e) => {
    const at = e.detail.painted_client_unix_ms;
    window.painted.push({ at, frame: e.detail.frame_id, age_ms: at - Date.parse(e.detail.captured_at),
      age_bound_ms: e.detail.age_bound_ms, superseded_reads: e.detail.superseded_reads });
  });
  setInterval(() => {
    const arm = document.querySelector(".drive-arm-actions button");
    const camera = document.querySelector('img[alt="Robot camera view"]');
    if (!arm) {
      previous = undefined;
      return;
    }
    const hint = document.querySelector('#drive-arm-hint[aria-hidden="false"]');
    const sample = {
      label: arm.textContent.trim(), disabled: arm.disabled, hint: hint?.textContent,
      hintHeight: hint?.clientHeight, hintWidth: hint?.clientWidth,
      hintFits: hint ? hint.scrollHeight <= hint.clientHeight + 1 && hint.scrollWidth <= hint.clientWidth : undefined,
      forwardDisabled: document.querySelector('.dpad button[aria-label="Forward"]')?.disabled,
      fault: document.querySelector(".drive-failure")?.textContent.trim(),
      notice: document.querySelector(".console-notice")?.textContent.trim(),
      camY: camera?.getBoundingClientRect().y, armY: arm.getBoundingClientRect().y,
      camHeight: camera?.getBoundingClientRect().height,
    };
    if (JSON.stringify(sample) !== previous) {
      window.controls.push({ at: Date.now(), ...sample });
      previous = JSON.stringify(sample);
    }
  }, 50);
}

export function verifyNeutralGuidance(ui) {
  const armed = ui.filter((s) => s.label === "Disarm and stop");
  const variants = new Set(armed.map((s) => JSON.stringify([s.hint, s.hintWidth, s.hintHeight])));
  if (!armed.length || variants.size !== 1 ||
      armed.some((s) => !s.hint || !s.hintFits || !s.hintWidth || !s.hintHeight)) {
    throw Error("Missing, unstable or clipped Drive guidance " + JSON.stringify([...variants]));
  }
}

// The test browser and simulator host share a wall clock. Record timing only,
// without retaining challenge values, epochs or session credentials.
export function observeLink(page, output) {
  const starts = new WeakMap();
  const pending = new Set();
  const cameraLog = (request, event) => {
    if (!request.url().includes("/api/frame.jpg?")) return;
    const at = Date.now();
    if (event === "start") {
      starts.set(request, at);
      pending.add(request);
    } else pending.delete(request);
    const started = starts.get(request);
    const elapsed = started == null ? null : at - started;
    appendFileSync(output + "/transfers.jsonl", JSON.stringify({
      event, at, started, elapsed, failure: request.failure()?.errorText,
    }) + "\n");
  };
  page.on("request", (r) => cameraLog(r, "start"));
  page.on("requestfailed", (r) => cameraLog(r, "failed"));
  page.on("requestfinished", async (request) => {
    if (!request.url().includes("/api/frame.jpg?")) return;
    cameraLog(request, "end");
    const response = await request.response();
    if (!response) return;
    const { startTime, requestStart, responseStart, responseEnd } = request.timing();
    const headers = response.headers();
    const row = { startTime, requestStart, responseStart, responseEnd, bytes: Number(headers["content-length"] ?? 0),
      status: response.status(), poll: new URL(request.url()).searchParams.get("trigger") === "latest",
      skipped: headers["x-frame-skip"],
      frame: headers["x-frame-id"], captured: Date.parse(headers["x-captured-at"]),
      sent: Number(headers["x-host-sent-unix-ms"]) };
    appendFileSync(output + "/images.jsonl", JSON.stringify(row) + "\n");
  });
  page.on("websocket", (socket) => {
    if (!socket.url().includes("/live")) return;
    for (const event of ["framereceived", "framesent"]) {
      socket.on(event, ({ payload }) => {
        const at = Date.now();
        const data = JSON.parse(payload.toString());
        const bytes = Buffer.byteLength(payload);
        const { type, server_time, code, action } = data;
        const age_ms = server_time ? at - Date.parse(server_time) : undefined;
        const summary = { at, event, bytes, type, code, action, age_ms, rtt_ms: data.status_rtt_ms,
          ready: data.control?.ready,
          armed: data.control?.armed, reason: data.control?.reason, frame: data.camera?.frame_id ?? data.frame_id };
        appendFileSync(output + "/wire.jsonl", JSON.stringify(summary) + "\n");
      });
    }
  });
  return () => pending.size;
}
