import { execFileSync } from "node:child_process";
import { readFile } from "node:fs/promises";

const packageJson = JSON.parse(await readFile("package.json", "utf8"));
const lock = JSON.parse(await readFile("package-lock.json", "utf8"));

const lockRoot = lock.packages?.[""];
if (packageJson.license !== "Apache-2.0") {
  throw new Error("package must remain Apache-2.0");
}
if (!lockRoot || !Object.keys(packageJson.dependencies ?? {}).length) {
  throw new Error("missing lockfile root or direct runtime dependencies");
}
for (const section of ["dependencies", "devDependencies"]) {
  const declared = Object.entries(packageJson[section] ?? {});
  const locked = lockRoot[section] ?? {};
  if (declared.length !== Object.keys(locked).length) {
    throw new Error(`lockfile root differs from package.json: ${section}`);
  }
  for (const [name, version] of declared) {
    const installed = lock.packages[`node_modules/${name}`];
    if (locked[name] !== version || installed?.version !== version ||
        (section === "dependencies" && (installed.dev || installed.optional))) {
      throw new Error(`lockfile version or dependency type mismatch for ${name}: expected exact pin ${version}`);
    }
  }
}
const allowed = new Set(["Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "MIT"]);
for (const [path, metadata] of Object.entries(lock.packages ?? {})) {
  if (typeof metadata !== "object" || metadata === null || !allowed.has(metadata.license)) {
    throw new Error(`unapproved or missing dependency license: ${path || "package root"}`);
  }
}
execFileSync(process.execPath, ["--experimental-strip-types", "tools/project-harness-discovery.ts", "--check"], { stdio: "inherit" });
console.log(`OK: ${Object.keys(lock.packages).length} package license records are allowlisted; direct runtime and development pins match the lockfile`);
