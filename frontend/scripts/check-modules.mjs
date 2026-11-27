// The frontends of external modules (src/modules/external/<key>/) may import only Zäme's surface
// ("zaeme", "zaeme/testing" in tests), Solid (solid-js, @solidjs/router, @solidjs/web), vitest in
// their tests, and their own files: no npm packages of their own (they would need package.json and
// the lockfile changed per instance) and nothing else of Zäme (it may change in any release).
// Runs with `npm run typecheck`. Exit 1 on a forbidden import.
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const external = fileURLToPath(new URL("../src/modules/external/", import.meta.url));
const ALLOWED = new Set(["zaeme", "solid-js", "@solidjs/router", "@solidjs/web"]);
const TESTS = new Set(["zaeme/testing", "vitest"]);
const IMPORT = /(?:^|\s|;)(?:import|export)\s[^"'`;]*?from\s*["']([^"']+)["']|import\(\s*["']([^"']+)["']\s*\)|^\s*import\s*["']([^"']+)["']/gm;

function files(dir) {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    if (name === "node_modules") return [];
    return statSync(p).isDirectory() ? files(p) : /\.(tsx?|css)$/.test(name) ? [p] : [];
  });
}

let bad = 0;
if (existsSync(external)) {
  for (const key of readdirSync(external)) {
    const dir = join(external, key);
    if (!statSync(dir).isDirectory()) continue;
    for (const file of files(dir)) {
      const test = relative(dir, file).split("/")[0] === "tests";
      for (const m of readFileSync(file, "utf8").matchAll(IMPORT)) {
        const spec = m[1] ?? m[2] ?? m[3];
        const own = spec.startsWith(".") && !relative(dir, resolve(dirname(file), spec)).startsWith("..");
        if (own || ALLOWED.has(spec) || (test && TESTS.has(spec))) continue;
        console.log(`${relative(external, file)}: import ${JSON.stringify(spec)} is not allowed in a module`);
        bad++;
      }
    }
  }
}
process.exit(bad ? 1 : 0);
