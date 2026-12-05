/** Browser presentation only. Original model masks/records are never modified. */
import { evidence } from "../../shared/api";
import { trackingMaskUrl, type DisplayObservation } from "./trackingTypes";

type Decoded = { image: HTMLImageElement; release: () => void };
export class TrackingAssetError extends Error {}

export type TrackingPair = {
  frame: DisplayObservation;
  source: HTMLImageElement;
  overlay: HTMLCanvasElement;
  outline: HTMLCanvasElement;
  release: () => void;
};

async function decodeAsset(url: string, signal: AbortSignal): Promise<Decoded> {
  let objectUrl = "",
    released = false;
  const image = new Image();
  const release = () => {
    if (released) return;
    released = true;
    image.removeAttribute("src");
    if (objectUrl) URL.revokeObjectURL(objectUrl);
  };
  let rejectAbort: (reason: Error) => void;
  const cancelled = new Promise<never>((_, reject) => {
    rejectAbort = reject;
  });
  const aborted = () => {
    release();
    rejectAbort(new DOMException("Presentation cancelled", "AbortError"));
  };
  signal.addEventListener("abort", aborted, { once: true });
  const decode = async () => {
    const response = await fetch(url, { signal });
    if (!response.ok) throw new Error(`Tracking image request failed (${response.status}).`);
    const blob = await response.blob();
    if (signal.aborted) throw new DOMException("Presentation cancelled", "AbortError");
    objectUrl = URL.createObjectURL(blob);
    image.src = objectUrl;
    await image.decode();
    if (signal.aborted) throw new DOMException("Presentation cancelled", "AbortError");
    return { image, release };
  };
  try {
    if (signal.aborted) throw new DOMException("Presentation cancelled", "AbortError");
    return await Promise.race([decode(), cancelled]);
  } catch (error) {
    release();
    if (signal.aborted) throw error;
    throw new TrackingAssetError(error instanceof Error ? error.message : String(error));
  } finally {
    signal.removeEventListener("abort", aborted);
  }
}

export async function loadTrackingPair(
  frame: DisplayObservation,
  signal: AbortSignal,
  color: [number, number, number],
): Promise<TrackingPair> {
  const controller = new AbortController();
  const abort = () => controller.abort();
  signal.addEventListener("abort", abort, { once: true });
  if (signal.aborted) controller.abort();
  let firstFailure: unknown = null;
  const load = (url: string) =>
    decodeAsset(url, controller.signal).catch((error) => {
      firstFailure ??= error;
      controller.abort();
      throw error;
    });
  const results = await Promise.allSettled([
    load(evidence(frame.image_sha)),
    load(trackingMaskUrl(frame.mask_sha)),
  ]);
  signal.removeEventListener("abort", abort);
  const resources = results.flatMap((result) =>
    result.status === "fulfilled" ? [result.value] : [],
  );
  const release = () => resources.forEach((resource) => resource.release());
  try {
    const failure = results.find((result) => result.status === "rejected");
    if (failure?.status === "rejected") throw firstFailure ?? failure.reason;
    if (signal.aborted) throw new DOMException("Presentation cancelled", "AbortError");
    const [source, mask] = resources.map((resource) => resource.image);
    const { width, height } = frame;
    if (
      !Number.isInteger(width) ||
      !Number.isInteger(height) ||
      width < 1 ||
      height < 1 ||
      width * height > 4_194_304 ||
      source.naturalWidth !== width ||
      source.naturalHeight !== height ||
      mask.naturalWidth !== width ||
      mask.naturalHeight !== height
    )
      throw new Error("Tracking image/mask dimensions do not match their observation.");
    const overlay = document.createElement("canvas"),
      outline = document.createElement("canvas");
    overlay.width = outline.width = width;
    overlay.height = outline.height = height;
    const context = overlay.getContext("2d", { willReadFrequently: true })!;
    context.drawImage(mask, 0, 0);
    const input = context.getImageData(0, 0, width, height);
    const fill = context.createImageData(width, height),
      edge = context.createImageData(width, height);
    const foreground = (x: number, y: number) =>
      x >= 0 && x < width && y >= 0 && y < height && input.data[(y * width + x) * 4] === 255;
    for (let y = 0; y < height; y++)
      for (let x = 0; x < width; x++) {
        const i = (y * width + x) * 4,
          value = input.data[i];
        if (
          (value !== 0 && value !== 255) ||
          input.data[i + 1] !== value ||
          input.data[i + 2] !== value ||
          input.data[i + 3] !== 255
        )
          throw new Error("Tracking mask is not an original binary bitmap.");
        if (!value) continue;
        fill.data[i] = edge.data[i] = color[0];
        fill.data[i + 1] = edge.data[i + 1] = color[1];
        fill.data[i + 2] = edge.data[i + 2] = color[2];
        fill.data[i + 3] = 48;
        if (
          !foreground(x - 2, y) ||
          !foreground(x + 2, y) ||
          !foreground(x, y - 2) ||
          !foreground(x, y + 2)
        )
          edge.data[i + 3] = 245;
      }
    context.putImageData(fill, 0, 0);
    outline.getContext("2d")!.putImageData(edge, 0, 0);
    return { frame, source, overlay, outline, release };
  } catch (error) {
    release();
    throw error;
  }
}

export type AnnotationOptions = { mask: boolean; outline: boolean; box: boolean };
export function drawTrackingPair(
  canvas: HTMLCanvasElement,
  back: HTMLCanvasElement,
  pair: TrackingPair,
  options: AnnotationOptions,
  label: string,
) {
  const rect = canvas.getBoundingClientRect();
  if (!rect.width || !rect.height) return false;
  const dpr = Math.min(devicePixelRatio || 1, 3),
    w = Math.round(rect.width * dpr),
    h = Math.round(rect.height * dpr);
  if (back.width !== w || back.height !== h) {
    back.width = w;
    back.height = h;
  }
  const context = back.getContext("2d")!;
  context.setTransform(dpr, 0, 0, dpr, 0, 0);
  const style = getComputedStyle(canvas),
    amber = style.getPropertyValue("--instrument-amber").trim(),
    black = style.getPropertyValue("--optical-black").trim();
  context.fillStyle = black;
  context.fillRect(0, 0, rect.width, rect.height);
  const f = pair.frame,
    scale = Math.min(rect.width / f.width, rect.height / f.height),
    x = (rect.width - f.width * scale) / 2,
    y = (rect.height - f.height * scale) / 2;
  context.drawImage(pair.source, x, y, f.width * scale, f.height * scale);
  if (options.mask) context.drawImage(pair.overlay, x, y, f.width * scale, f.height * scale);
  if (options.outline) context.drawImage(pair.outline, x, y, f.width * scale, f.height * scale);
  if (options.box && f.xyxy) {
    const [a, b, c, d] = f.xyxy;
    if (
      ![a, b, c, d].every(Number.isFinite) ||
      a < 0 ||
      b < 0 ||
      c <= a ||
      d <= b ||
      c > f.width ||
      d > f.height
    )
      throw new Error("Tracking extent is outside its source image.");
    const left = x + a * scale,
      top = y + b * scale,
      bw = (c - a) * scale,
      bh = (d - b) * scale,
      k = Math.min(12, bw / 3, bh / 3);
    context.strokeStyle = amber;
    context.lineWidth = 2;
    context.beginPath();
    for (const [px, py, dx, dy] of [
      [left, top, 1, 1],
      [left + bw, top, -1, 1],
      [left, top + bh, 1, -1],
      [left + bw, top + bh, -1, -1],
    ]) {
      context.moveTo(px + dx * k, py);
      context.lineTo(px, py);
      context.lineTo(px, py + dy * k);
    }
    context.stroke();
    context.font = "600 12px Manrope, sans-serif";
    const tw = Math.min(context.measureText(label).width + 16, rect.width - 16),
      tx = Math.max(4, Math.min(left, rect.width - tw - 4)),
      ty = top >= 27 ? top - 26 : Math.min(top + bh + 4, rect.height - 26);
    context.fillStyle = black;
    context.fillRect(tx, ty, tw, 23);
    context.fillStyle = amber;
    context.fillText(label, tx + 8, ty + 16, tw - 16);
  }
  // The onscreen canvas is persistent. A complete source/mask/annotation swaps in one draw.
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w;
    canvas.height = h;
  }
  const front = canvas.getContext("2d")!;
  front.globalCompositeOperation = "copy";
  front.drawImage(back, 0, 0);
  front.globalCompositeOperation = "source-over";
  return true;
}
