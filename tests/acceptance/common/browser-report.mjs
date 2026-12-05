import { randomUUID } from "node:crypto";
import { rename, rm, writeFile } from "node:fs/promises";

export async function writeBrowserReport(path, report) {
  // Live control snapshots can carry a short-lived Arm/Drive challenge.
  const json = JSON.stringify(report, (key, value) => key === "challenge" ? undefined : value, 2);
  // Readers may inspect the previous snapshot while the new one is written.
  const pending = `${path}.${randomUUID()}.tmp`;
  try {
    await writeFile(pending, json + "\n", { flag: "wx", mode: 0o600 });
    await rename(pending, path);
  } finally {
    await rm(pending, { force: true });
  }
}
