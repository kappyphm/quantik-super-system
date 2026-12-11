// Verifies every t("key") call resolves to a dictionary entry, every entry has
// non-empty vi + en text, and no key is declared in two area files of
// src/lib/dictionary/. Run: pnpm check:i18n
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";

const SRC = new URL("../src", import.meta.url).pathname;
const DICT_DIR = join(SRC, "lib/dictionary");

const entryRe =
  /^(\s*)([a-z0-9_]+): \{ vi: "((?:[^"\\]|\\.)*)", en: "((?:[^"\\]|\\.)*)" \},?$/gm;
const entries = new Map();
const errors = [];
for (const name of readdirSync(DICT_DIR).filter((n) => n.endsWith(".ts") && n !== "index.ts").sort()) {
  const text = readFileSync(join(DICT_DIR, name), "utf8");
  for (const m of text.matchAll(entryRe)) {
    const seen = entries.get(m[2]);
    if (seen) errors.push(`duplicate key "${m[2]}" in ${seen.file} and ${name}`);
    else entries.set(m[2], { vi: m[3], en: m[4], file: name });
  }
}

const used = new Set();
for (const [key, { vi, en }] of entries) {
  if (!vi.trim() || !en.trim()) errors.push(`empty text: ${key}`);
}

function walk(dir) {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) walk(p);
    else if (/\.(ts|tsx)$/.test(name)) {
      const text = readFileSync(p, "utf8");
      for (const m of text.matchAll(/\bt\("([a-z0-9_]+)"(?:,|\))/g)) {
        used.add(m[1]);
        if (!entries.has(m[1])) errors.push(`unknown key "${m[1]}" in ${p}`);
      }
      // Label maps reference keys as plain strings, e.g. BUY_NOW: "lbl_mua_ngay".
      for (const m of text.matchAll(/"([a-z0-9_]+)"/g)) {
        if (entries.has(m[1])) used.add(m[1]);
      }
    }
  }
}
walk(SRC);

const unused = [...entries.keys()].filter((k) => !used.has(k));
if (unused.length) console.warn(`unused keys (${unused.length}): ${unused.join(", ")}`);
if (errors.length) {
  console.error(errors.join("\n"));
  process.exit(1);
}
console.log(`i18n OK: ${entries.size} entries, ${used.size} keys used`);
