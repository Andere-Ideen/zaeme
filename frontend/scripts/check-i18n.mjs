// Every UI text must have a French, an Italian and an English translation (German is the source).
// Finds t("…"), tHtml("…") and N_("…") calls in src/ and checks src/locale/{fr,it,en}.json.
// The external modules (src/modules/external/<key>/) are checked each against their own
// locale/*.json; a text core's catalog translates counts as translated (their lookup falls back to it).
// Usage: node scripts/check-i18n.mjs                -> core, then every external module; exit 1 if missing
//        node scripts/check-i18n.mjs --module <dir> -> one module's folder only
//        node scripts/check-i18n.mjs --keys         -> core's keys as JSON (for tooling)
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../src/", import.meta.url));
const external = join(root, "modules", "external");
const LANGS = ["fr", "it", "en"];
const CALL = /\b(?:t|tHtml|N_)\(\s*(["'])((?:\\.|(?!\1).)*)\1/g;

function files(dir, skip) {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    if (p === skip) return [];
    return statSync(p).isDirectory() ? files(p, skip) : /\.tsx?$/.test(name) ? [p] : [];
  });
}

export function sourceKeys(dir = root, skip = external) {
  const keys = new Set();
  for (const f of files(dir, skip)) {
    for (const m of readFileSync(f, "utf8").matchAll(CALL)) {
      keys.add(m[2].replace(/\\(["'\\])/g, "$1").replace(/\\n/g, "\n"));
    }
  }
  return [...keys].sort();
}

const catalog = (dir, lang) => {
  const p = join(dir, `${lang}.json`);
  return existsSync(p) ? JSON.parse(readFileSync(p, "utf8")) : {};
};

/** Missing keys of `keys` in `dir`'s catalogs (`fallback`: core's, which count as translated). */
function check(name, keys, dir, fallback = null) {
  let missing = 0;
  for (const lang of LANGS) {
    const cat = catalog(dir, lang);
    const core = fallback ? catalog(fallback, lang) : {};
    for (const k of keys) {
      if (!cat[k] && !core[k]) {
        console.log(`${name}${lang}: missing ${JSON.stringify(k)}`);
        missing++;
      }
    }
    const used = new Set(keys);
    for (const k of Object.keys(cat)) if (!used.has(k)) console.log(`${name}${lang}: unused ${JSON.stringify(k)}`);
  }
  return missing;
}

const checkModule = (dir) => check(`${dir}: `, sourceKeys(dir, null), join(dir, "locale"), join(root, "locale"));

const at = process.argv.indexOf("--module");
if (at > 0) {
  process.exit(checkModule(resolve(process.argv[at + 1])) ? 1 : 0);
}
const keys = sourceKeys();
if (process.argv.includes("--keys")) {
  console.log(JSON.stringify(keys, null, 1));
  process.exit(0);
}
let missing = check("", keys, join(root, "locale"));
if (existsSync(external)) {
  for (const name of readdirSync(external)) {
    const dir = join(external, name);
    if (statSync(dir).isDirectory()) missing += checkModule(dir);
  }
}
process.exit(missing ? 1 : 0);
