import { execFileSync } from "node:child_process";

export const env = process.env;
export const artifacts = env.SCOUT_ACCEPTANCE_ARTIFACTS;
export const operator = "http://127.0.0.1:" + env.SCOUT_OPERATOR_PORT;
export const admin = "http://127.0.0.1:" + env.SCOUT_ADMIN_PORT;

function compose(project, files, args) {
  return execFileSync("docker", [
    "compose", "-p", project, ...files.flatMap(file => ["-f", file]), ...args,
  ], { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });
}

export const consoleStack = (...args) => compose(env.SCOUT_CONSOLE_PROJECT, [
  "deployment/scout/compose.single-robot.yaml",
  ...(env.SCOUT_ACCEPTANCE_CONSOLE_OVERRIDE ? [env.SCOUT_ACCEPTANCE_CONSOLE_OVERRIDE] : []),
], args);

export const scout = (...args) => consoleStack("exec", "-T", "scout", ...args);

export const credential = name => scout("cat", "/run/scout/" + name).trim();

export const simulator = (...args) => compose(env.SCOUT_SIMULATION_PROJECT,
  ["deployment/simulation/compose.yaml", env.SCOUT_SIMULATOR_DIR + "/services.json"], args);

export const button = (scope, name) => scope.getByRole("button", { name, exact: true });
