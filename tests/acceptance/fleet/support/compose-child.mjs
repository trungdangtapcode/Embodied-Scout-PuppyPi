import { readFile, readdir } from "node:fs/promises";

export async function composeChild(supervisorPid, project, action) {
  for (const thread of await readdir(`/proc/${supervisorPid}/task`)) {
    const children = await readFile(`/proc/${supervisorPid}/task/${thread}/children`, "utf8").catch(() => "");
    for (const pid of children.trim().split(/\s+/).filter(Boolean)) {
      const cmd = (await readFile(`/proc/${pid}/cmdline`, "utf8").catch(() => "")).split("\0");
      if (cmd[0] === "docker" && cmd[1] === "compose" && cmd.includes(project) && cmd.includes(action)) return Number(pid);
    }
  }
  return 0;
}
