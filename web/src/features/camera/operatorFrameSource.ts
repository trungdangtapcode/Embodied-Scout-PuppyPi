import { apiPath } from "../../shared/api";
import type { FrameOrder } from "../../shared/latestFrame";
import { decodeCameraImage } from "./decodeCameraImage";

/** Keep only the identities of the two reads owned by latestFrameReader.
 * The token is per request. A cancelled read never blocks a later one.
 */
export function operatorFrameSource() {
  const active = new Set<string>();
  return async (id: string, painted: string, signal: AbortSignal, identify: (order: FrameOrder) => void) => {
    const token = Array.from(crypto.getRandomValues(new Uint8Array(16)),
      (b) => b.toString(16).padStart(2, "0")).join("");
    const headers = new Headers({ "X-Frame-Read": token });
    const peer = active.values().next().value;
    if (peer) headers.set("X-Frame-Peer", peer);
    active.add(token);
    try {
      const requestStarted = performance.now();
      const params = new URLSearchParams({ trigger: id || "latest" });
      if (painted) params.set("after", painted);
      const response = await fetch(apiPath(`/frame.jpg?${params}`), {
        signal, headers, cache: "no-store",
      });
      if (response.status === 204) return null;
      const frameId = response.headers.get("X-Frame-Id");
      const capturedAt = response.headers.get("X-Captured-At");
      const hostSent = response.headers.get("X-Host-Sent-Unix-Ms");
      const hostMonotonic = response.headers.get("X-Host-Sent-Monotonic-Ms");
      if (!response.ok || !frameId || !capturedAt)
        throw new Error("Camera frame unavailable or missing source identity/timestamp");
      const hostAgeAtResponseMs =
        hostSent === null ? NaN : Number(hostSent) - Date.parse(capturedAt);
      if (!Number.isFinite(hostAgeAtResponseMs) || hostAgeAtResponseMs < 0)
        throw new Error("Camera host response/capture clock is unavailable or inconsistent");
      // MockRobot and RemotePuppyPiClient both construct this project-owned
      // identity as source-session:source-sequence, independent of HTTP order.
      const split = frameId.lastIndexOf(":");
      const session = frameId.slice(0, split);
      const sequenceText = frameId.slice(split + 1);
      if (split < 1 || !/^\d+$/.test(sequenceText) || !Number.isSafeInteger(Number(sequenceText)))
        throw new Error("Camera source identity is invalid");
      const order = { session, sequence: Number(sequenceText) };
      identify(order);
      signal.throwIfAborted();
      const blob = await response.blob();
      const bodyReadyAt = performance.now();
      return {
        blob,
        ...await decodeCameraImage(blob, frameId, signal),
        hostAgeAtResponseMs,
        bodyReadyAt,
        transferMs: bodyReadyAt - requestStarted,
        hostClock: hostMonotonic !== null && Number.isFinite(Number(hostMonotonic))
          ? { sentAtMs: Number(hostMonotonic), requestStartedAtMs: requestStarted } : undefined,
        capturedAt,
        frameId,
        order,
      };
    } finally {
      active.delete(token);
    }
  };
}
