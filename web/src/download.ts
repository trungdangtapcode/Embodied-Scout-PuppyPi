/** Native export is restricted to the selected host and Android's save picker. */
type ExportBridge = {
  postMessage(message: string): void;
  onmessage: ((event: { data: string }) => void) | null;
};
declare global {
  interface Window {
    ScoutExport?: ExportBridge;
  }
}
const MAX_BYTES = 16 * 1024 * 1024;
let pending = false;
let fetching = false;

async function saveBlob(blob: Blob, name: string): Promise<void> {
  const bridge = window.ScoutExport;
  if (!bridge) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    return;
  }
  if (pending) throw new Error("Finish the current file export first.");
  if (blob.size > MAX_BYTES) throw new Error("Android exports are limited to 16 MiB per file.");
  pending = true;
  try {
    const bytes = new Uint8Array(await blob.arrayBuffer());
    let binary = "";
    for (let offset = 0; offset < bytes.length; offset += 8192)
      binary += String.fromCharCode(...bytes.subarray(offset, offset + 8192));
    await new Promise<void>((resolve, reject) => {
      bridge.onmessage = ({ data }) => {
        try {
          const result = JSON.parse(data);
          if (result.error) reject(new Error(result.error));
          else resolve(); // Includes explicit user cancellation: no success toast.
        } catch (error) {
          reject(error);
        }
      };
      bridge.postMessage(JSON.stringify({ name, mime: blob.type, data: btoa(binary) }));
    });
  } finally {
    bridge.onmessage = null;
    pending = false;
  }
}

export async function saveJSON(value: unknown, name: string): Promise<void> {
  if (fetching) throw new Error("Finish the current file export first.");
  return saveBlob(new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }), name);
}

export async function saveURL(path: string, name: string): Promise<void> {
  const url = new URL(path, location.href);
  if (url.origin !== location.origin) throw new Error("Export must come from the selected server.");
  if (!window.ScoutExport) {
    const link = document.createElement("a");
    link.href = url.href;
    link.download = name;
    link.click();
    return;
  }
  if (fetching || pending) throw new Error("Finish the current file export first.");
  fetching = true;
  try {
    const response = await fetch(url, {
      credentials: "same-origin",
      signal: AbortSignal.timeout(30000),
    });
    if (!response.ok) throw new Error(`Export failed: HTTP ${response.status}`);
    // Stream with a size cap rather than buffering an unbounded camera recording.
    const reader = response.body?.getReader();
    if (!reader) throw new Error("The server returned no export body.");
    const parts: Uint8Array<ArrayBuffer>[] = [];
    let size = 0;
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        size += value.length;
        if (window.ScoutExport && size > MAX_BYTES)
          throw new Error("Android exports are limited to 16 MiB per file.");
        parts.push(value);
      }
    } finally {
      await reader.cancel();
    }
    await saveBlob(
      new Blob(parts, { type: response.headers.get("Content-Type") || "application/octet-stream" }),
      name,
    );
  } finally {
    fetching = false;
  }
}

export function showExportError(error: unknown): void {
  window.alert(error instanceof Error ? error.message : String(error));
}
