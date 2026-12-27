#!/usr/bin/env node
// Audit a built web app folder (dist/). No dependencies. See ../SKILL.md.
import { existsSync, readFileSync, readdirSync, realpathSync, statSync, writeFileSync } from "node:fs";
import { dirname, extname, join, posix, relative, resolve, sep } from "node:path";
import { pathToFileURL } from "node:url";
import { parseArgs } from "node:util";
import { gzipSync } from "node:zlib";

const HELP = `usage: build-check <dist> [options]
  --entry FILE          page to start from (default index.html)
  --max-initial-js KB   gzipped JavaScript needed before first render (default 200)
  --max-initial-css KB  gzipped CSS (default 50)
  --lazy NAME           a chunk whose name contains NAME must exist and load on demand; repeatable
  --baseline FILE       earlier --json report to compare sizes with
  --max-growth PCT      allowed growth over the baseline (default 10)
  --allow-host HOST     third-party host the page may load from; repeatable
  --json FILE           write the report
exit: 0 pass, 1 problems, 2 could not run`;

export class UsageError extends Error {}

// Names only: a match is reported by kind and file, and the value is never printed.
const SECRETS = {
  "Google API key": /AIza[0-9A-Za-z_-]{35}/,
  "GitHub token": /\bgh[pousr]_[0-9A-Za-z]{36}|\bgithub_pat_[0-9A-Za-z_]{60}/,
  "OpenAI or Anthropic key": /\bsk-(?:ant-|proj-)?[0-9A-Za-z_-]{32}/,
  "AWS access key": /\b(?:AKIA|ASIA)[0-9A-Z]{16}\b/,
  "Slack token": /\bxox[abprs]-[0-9A-Za-z-]{20}/,
  "private key": /-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----/,
};
const DEV = {
  "React development build": /react(?:-dom)?(?:-client)?\.development\.js|\bjsxDEV\s*\(/,
  "Vite dev client": /\/@vite\/client|__vite_plugin_react_preamble/,
  "local server address": /\b(?:https?|wss?):\/\/(?:localhost|127\.0\.0\.1)(?::\d+)?/,
};
const HOME = /(?:\/home\/|\/Users\/|[A-Z]:\\\\?Users\\\\?)[A-Za-z0-9._-]+/;
const TEXT = new Set([".html", ".js", ".mjs", ".css", ".json", ".svg", ".map", ".txt", ".webmanifest"]);

function walk(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const path = join(dir, e.name);
    return e.isDirectory() ? walk(path) : e.isFile() ? [path] : [];
  });
}

const matches = (text, re) => [...text.matchAll(re)].map((m) => m[1]);

/** Asset references in one file, as [url, how]. */
export function references(name, text) {
  if (name.endsWith(".html")) {
    const out = [];
    for (const tag of text.match(/<(?:script|link|img|source|audio|video|iframe)\b[^>]*>/gi) ?? []) {
      const url = /\s(?:src|href)\s*=\s*["']?([^"'\s>]+)/i.exec(tag)?.[1];
      if (!url) continue;
      const rel = /\srel\s*=\s*["']?([^"'>]+)/i.exec(tag)?.[1] ?? "";
      if (/^<link/i.test(tag) && !/stylesheet|icon|preload|manifest/i.test(rel)) continue;
      out.push([url, /^<script/i.test(tag) || /modulepreload/i.test(rel) || /stylesheet/i.test(rel) ? "initial" : "asset"]);
    }
    return out;
  }
  if (name.endsWith(".css")) return [...matches(text, /url\(\s*["']?([^"')]+)["']?\s*\)/g).map((u) => [u, "asset"]), ...matches(text, /@import\s+["']([^"']+)["']/g).map((u) => [u, "initial"])];
  if (/\.m?js$/.test(name))
    return [
      ...matches(text, /(?:^|[;}\s])(?:import|export)\s*(?:[\w$*{][^"'`;()]*?from\s*)?["'](\.{0,2}\/[^"']+\.m?js)["']/g).map((u) => [u, "initial"]),
      ...matches(text, /\bimport\(\s*["'`](\.{0,2}\/[^"'`]+\.m?js)["'`]/g).map((u) => [u, "lazy"]),
    ];
  return [];
}

export function audit(dir, o = {}) {
  const root = realpathSync(resolve(dir));
  const entry = o.entry ?? "index.html";
  if (!existsSync(join(root, entry))) throw new UsageError(`no ${entry} in ${dir}; build first`);
  const problems = [];
  const notes = [];
  const add = (check, file, message) => problems.push({ check, file, message });
  const files = new Map(walk(root).map((p) => [relative(root, p).split(sep).join("/"), p]));
  const text = (n) => readFileSync(files.get(n), "utf8");
  const gz = (n) => gzipSync(readFileSync(files.get(n))).length;

  for (const name of files.keys()) {
    if (!TEXT.has(extname(name))) continue;
    const body = text(name);
    for (const [kind, re] of Object.entries(SECRETS)) if (re.test(body)) add("secret", name, `contains what looks like a ${kind}; rotate it`);
    if (HOME.test(body)) add("home-path", name, "contains a path from the build computer");
    if (name.endsWith(".map")) add("source-map", name, "source map is shipped; anyone can read the original source");
    else if (/\.(m?js|html)$/.test(name)) for (const [kind, re] of Object.entries(DEV)) if (re.test(body)) add("dev-leftover", name, kind);
  }

  // Follow references from the entry page; "initial" ones load before first render.
  const initial = new Set();
  const lazy = new Set();
  const seen = new Set();
  const visit = (name, early) => {
    const key = `${name}|${early}`;
    if (seen.has(key)) return;
    seen.add(key);
    (early ? initial : lazy).add(name);
    for (const [raw, how] of references(name, text(name))) {
      if (/^(data:|blob:|#|about:|mailto:)/i.test(raw)) continue;
      if (/^(https?:)?\/\//i.test(raw)) {
        const host = new URL(raw, "https://x").host;
        if (!(o.allowHosts ?? []).includes(host)) add("third-party", name, `loads from ${host}`);
        continue;
      }
      const clean = decodeURI(raw.replace(/[?#].*/, ""));
      const target = clean.startsWith("/") ? posix.normalize(clean.slice(1)) : posix.normalize(posix.join(dirname(name), clean));
      if (!files.has(target)) add("missing-file", name, `refers to ${clean}, which is not in the build`);
      else if (how !== "asset" || target.endsWith(".css")) visit(target, early && how === "initial");
    }
  };
  visit(entry, true);
  for (const n of initial) lazy.delete(n);

  const html = text(entry);
  if (!/^\s*<!doctype html>/i.test(html)) add("html", entry, "no <!doctype html>; browsers use quirks mode");
  if (!/<html[^>]*\slang=/i.test(html)) add("html", entry, "no lang attribute");
  if (!/<meta[^>]*name=["']?viewport/i.test(html)) add("html", entry, "no viewport meta tag");
  if (!/<title>\s*[^<\s]/i.test(html)) add("html", entry, "no title");

  const sum = (names, re) => names.filter((n) => re.test(n)).reduce((n, f) => n + gz(f), 0);
  const sizes = {
    initialJs: sum([...initial], /\.m?js$/), initialCss: sum([...initial], /\.css$/),
    lazyJs: sum([...lazy], /\.m?js$/), total: [...files.values()].reduce((n, f) => n + statSync(f).size, 0),
  };
  const kb = (n) => `${(n / 1024).toFixed(1)} KB`;
  for (const [key, label, max] of [["initialJs", "initial JavaScript", o.maxInitialJs ?? 200], ["initialCss", "initial CSS", o.maxInitialCss ?? 50]])
    if (sizes[key] > max * 1024) add("too-big", entry, `${label} is ${kb(sizes[key])} gzipped; the limit is ${max} KB`);
  for (const want of o.lazy ?? []) {
    if ([...initial].some((n) => /\.m?js$/.test(n) && n.includes(want))) add("not-lazy", want, "loads up front but should load on demand");
    else if (![...lazy].some((n) => n.includes(want))) add("not-lazy", want, "no on-demand chunk has this name; it may be bundled into the main file");
  }
  if (o.baseline) {
    const allowed = 1 + (o.maxGrowth ?? 10) / 100;
    for (const key of ["initialJs", "initialCss", "total"]) {
      const old = o.baseline.sizes?.[key];
      if (old > 0 && sizes[key] > old * allowed) add("grew", key, `${kb(old)} to ${kb(sizes[key])}, more than ${o.maxGrowth ?? 10}%`);
    }
  }
  const scripts = [...initial, ...lazy].filter((n) => /\.(m?js|css)$/.test(n));
  const unhashed = scripts.filter((n) => !/[-.][A-Za-z0-9_-]{8,}\.(m?js|css)$/.test(n));
  if (unhashed.length) notes.push(`no content hash in: ${unhashed.join(", ")}; do not cache these for long`);
  const orphans = [...files.keys()].filter((n) => /\.m?js$/.test(n) && !initial.has(n) && !lazy.has(n));
  if (orphans.length) notes.push(`not reached from ${entry}: ${orphans.slice(0, 5).join(", ")}${orphans.length > 5 ? ` and ${orphans.length - 5} more` : ""}`);
  return { entry, files: files.size, sizes, initial: [...initial], lazy: [...lazy], problems, notes };
}

export function parseOptions(argv) {
  const many = { type: "string", multiple: true, default: [] };
  let v, positionals;
  try {
    ({ values: v, positionals } = parseArgs({
      args: argv, allowPositionals: true,
      options: {
        entry: { type: "string" }, "max-initial-js": { type: "string" }, "max-initial-css": { type: "string" }, lazy: many,
        baseline: { type: "string" }, "max-growth": { type: "string" }, "allow-host": many, json: { type: "string" }, help: { type: "boolean" },
      },
    }));
  } catch (e) {
    throw new UsageError(e.message);
  }
  if (v.help) return { help: true };
  if (positionals.length !== 1) throw new UsageError("give exactly one build folder");
  const number = (name) => {
    if (v[name] === undefined) return undefined;
    const n = Number(v[name]);
    if (!(n >= 0) || v[name].trim() === "") throw new UsageError(`--${name} must be a number`);
    return n;
  };
  let baseline;
  if (v.baseline) {
    try {
      baseline = JSON.parse(readFileSync(v.baseline, "utf8"));
    } catch (e) {
      throw new UsageError(`--baseline: ${e.message}`);
    }
  }
  return {
    dir: positionals[0], entry: v.entry, maxInitialJs: number("max-initial-js"), maxInitialCss: number("max-initial-css"),
    lazy: v.lazy, baseline, maxGrowth: number("max-growth"), allowHosts: v["allow-host"], json: v.json,
  };
}

function main() {
  try {
    const o = parseOptions(process.argv.slice(2));
    if (o.help) return console.log(HELP);
    if (!existsSync(o.dir)) throw new UsageError(`no such folder: ${o.dir}`);
    const r = audit(o.dir, o);
    if (o.json) writeFileSync(o.json, JSON.stringify(r, null, 2) + "\n");
    for (const p of r.problems) console.log(`${p.check}\t${p.file}\t${p.message}`);
    for (const n of r.notes) console.log(`note\t${n}`);
    const kb = (n) => (n / 1024).toFixed(1);
    console.log(`${r.problems.length} problems. ${r.files} files, ${kb(r.sizes.total)} KB. Gzipped: initial JS ${kb(r.sizes.initialJs)} KB, CSS ${kb(r.sizes.initialCss)} KB, on-demand JS ${kb(r.sizes.lazyJs)} KB.`);
    process.exitCode = r.problems.length ? 1 : 0;
  } catch (e) {
    console.error(`build-check: ${e instanceof UsageError ? e.message : e.stack}`);
    process.exitCode = 2;
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) main();
