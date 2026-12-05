import { execFileSync } from "node:child_process";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { env } from "../../../support/browser.mjs";

export async function bindAlphaCpuCounters(services) {
  if (!/^acceptance-fleet-[a-z0-9]+$/.test(env.SCOUT_FLEET_PROJECT ?? "")) {
    throw Error("Expected a disposable Fleet project.");
  }
  const containers = services.map(service => `${env.SCOUT_FLEET_PROJECT}-alpha-${service}-1`);
  const data = JSON.parse(execFileSync("docker", ["inspect", ...containers], { encoding: "utf8", timeout: 5000 }));
  const bound = await Promise.all(data.map(async ({ HostConfig, State }, index) => {
    const cgroup = (await readFile(`/proc/${State.Pid}/cgroup`, "utf8")).split("\n").find(line => line.startsWith("0::"));
    if (!cgroup) throw Error("Expected a unified Linux cgroup.");
    const path = join("/sys/fs/cgroup", cgroup.slice(3));
    const quota = (await readFile(join(path, "cpu.max"), "utf8")).trim();
    return { service: services[index], path, quota, period: HostConfig.CpuPeriod };
  }));
  return async () => Object.fromEntries(await Promise.all(bound.map(async ({ service, path, quota, period }) => {
    const stats = await readFile(join(path, "cpu.stat"), "utf8");
    return [service, {
      configured_period_us: period,
      effective: quota,
      counters: Object.fromEntries(stats.trim().split("\n").map(line => {
        const [key, value] = line.split(" ");
        return [key, Number(value)];
      })),
    }];
  })));
}
