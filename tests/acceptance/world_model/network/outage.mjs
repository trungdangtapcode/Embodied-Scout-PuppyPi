import { execFile, execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { promisify } from "node:util";

const execute = promisify(execFile);

// Only the test network namespace is signalled. Neither the GPU nor the
// simulator is stopped. The normal worker client must observe the disconnect.
export function linkOutage(directory, role) {
  if (!directory) return null;
  if (!["worker", "operator"].includes(role)) throw Error("Unknown link");
  const read = (file) => readFileSync(resolve(directory, file), "utf8").trim();
  const [source, destination] = role === "worker" ? [18577, 18576] : [18087, 18086];
  if (!read("parameters").startsWith(`source_port=${source}\ndestination_port=${destination}\n`)) {
    throw Error("Expected the isolated " + role + " link");
  }
  const id = read("container.id");
  const owner = read("owner");
  const docker = (...args) => execFileSync("docker", args, { encoding: "utf8", timeout: 4000 }).trim();
  if (!/^[a-f0-9]{64}$/.test(id) || !/^scout-netem-[a-f0-9]{12}$/.test(owner) ||
      docker("inspect", "-f", '{{index .Config.Labels "org.puppypi.owner"}} {{.HostConfig.NetworkMode}}', id)
        !== owner + " none") {
    throw Error("Unexpected test link owner");
  }
  const timeline = { owner, role };
  return {
    timeline,
    async reception(profile) {
      if (role !== "operator" || !["moderate", "severe"].includes(profile)) throw Error("Unknown reception");
      const target = profile === "severe" ? [400, 100, 2] : [150, 40, 1];
      const tc = async (...args) => (await execute("docker", [
        "exec", id, "/n/ld-linux-x86-64.so.2", "--library-path", "/n", "/n/tc", ...args,
      ], { timeout: 4000 })).stdout;
      // Change only this private loopback qdisc. Preserve sockets, queue
      // identity and cumulative drop counters across both transitions.
      const requested = Date.now();
      const [ms, jitter, loss] = target;
      await tc("qdisc", "change", "dev", "lo", "root", "netem", "limit", "400",
        "delay", ms + "ms", jitter + "ms", "loss", "random", loss + "%");
      const applied = Date.now();
      const [qdisc] = JSON.parse(await tc("-s", "-j", "qdisc", "show", "dev", "lo"));
      if (qdisc.kind !== "netem" || qdisc.options.delay.delay !== ms / 1000 ||
          qdisc.options.delay.jitter !== jitter / 1000 || qdisc.options["loss-random"].loss !== loss / 100)
        throw Error("Unexpected loopback impairment " + JSON.stringify(qdisc));
      return { requested, applied, sampled: Date.now(), profile, qdisc };
    },
    freeze() {
      if (role !== "operator" || timeline.frozen) throw Error("Expected a fresh operator link");
      docker("pause", id);
      timeline.frozen = Date.now();
    },
    thaw() {
      if (!timeline.frozen || timeline.thawed) return;
      docker("unpause", id);
      timeline.thawed = Date.now();
    },
    interrupt() {
      if (timeline.offline) return;
      docker("kill", "--signal=USR1", id);
      timeline.offline = Date.now();
    },
    restore() {
      if (!timeline.offline || timeline.restored) return;
      docker("kill", "--signal=USR2", id);
      timeline.restored = Date.now();
    },
  };
}
