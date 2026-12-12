#!/usr/bin/env node
import { spawnSync } from "node:child_process";

const args = process.argv.slice(2);

function run(cmd, cmdArgs) {
  return spawnSync(cmd, cmdArgs, { stdio: "inherit" });
}

let res = run("m303", args);
if (res.error && res.error.code === "ENOENT") {
  const py = run("python3", ["--version"]).status === 0 ? "python3" : "python";
  const check = spawnSync(py, ["-c", "import mark303"], { stdio: "ignore" });
  if (check.status !== 0) {
    console.log("Installing mark303 Python runtime...");
    run(py, ["-m", "pip", "install", "mark303"]);
  }
  res = run(py, ["-m", "mark303.main", ...args]);
}

process.exit(res.status ?? 0);
