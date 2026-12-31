import { execFileSync } from "node:child_process";
import path from "node:path";

export function installPackages(dir: string, packages: string[]) {
  const args = ["install", "--prefix", dir, "--no-audit", "--no-fund", "--save-exact", ...packages];
  if (process.platform === "win32") {
    const npm = process.env.npm_execpath ??
      path.join(path.dirname(process.execPath), "node_modules", "npm", "bin", "npm-cli.js");
    execFileSync(process.execPath, [npm, ...args]);
  } else {
    execFileSync("npm", args);
  }
}
