import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { UsageError, audit, parseOptions, references } from "./build-check.mjs";

const HTML = (body) => `<!doctype html><html lang="en"><meta name="viewport" content="x"><title>T</title>${body}`;
const MAIN = '<script type="module" src="/assets/main-abcd1234.js"></script>';

function build(t, files) {
  const dir = mkdtempSync(join(tmpdir(), "build-check-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  for (const [name, body] of Object.entries(files)) {
    mkdirSync(dirname(join(dir, name)), { recursive: true });
    writeFileSync(join(dir, name), body);
  }
  return dir;
}
const checks = (r) => r.problems.map((p) => p.check).sort();

test("a clean build passes and lazy chunks are told apart", (t) => {
  const dir = build(t, {
    "index.html": HTML(`${MAIN}<link rel="stylesheet" href="./assets/a-abcd1234.css">`),
    "assets/main-abcd1234.js": 'import{x}from"./dep-abcd1234.js";const v=()=>import("./charts-abcd1234.js")',
    "assets/dep-abcd1234.js": "export const x=1",
    "assets/charts-abcd1234.js": 'import{x}from"./dep-abcd1234.js";',
    "assets/a-abcd1234.css": "a{background:url(./p.png)}b{background:url(data:x)}",
    "assets/p.png": "x",
  });
  const r = audit(dir, { lazy: ["charts"] });
  assert.deepEqual(r.problems, []);
  assert.deepEqual(r.lazy, ["assets/charts-abcd1234.js"]);
  assert.ok(r.initial.includes("assets/dep-abcd1234.js"));
});

test("each seeded fault is found, and secrets are not echoed", (t) => {
  const key = `AIza${"b".repeat(35)}`;
  const dir = build(t, {
    "index.html": `<html>${MAIN}<img src="/gone.png"><script src="https://cdn.example/x.js"></script>`,
    "assets/main-abcd1234.js": `const k="${key}",p="${["", "home", "someone", "app"].join("/")}",u="ws://localhost:5173"`,
    "assets/main-abcd1234.js.map": "{}",
  });
  const r = audit(dir, { lazy: ["charts"], maxInitialJs: 0 });
  assert.deepEqual(checks(r), ["dev-leftover", "home-path", "html", "html", "html", "html", "missing-file", "not-lazy", "secret", "source-map", "third-party", "too-big"]);
  assert.ok(!JSON.stringify(r).includes(key));
});

test("an eager chunk that should be lazy is reported", (t) => {
  const dir = build(t, { "index.html": HTML(MAIN), "assets/main-abcd1234.js": 'import"./charts-abcd1234.js"', "assets/charts-abcd1234.js": "" });
  assert.match(audit(dir, { lazy: ["charts"] }).problems[0].message, /up front/);
});

test("growth over a baseline is reported", (t) => {
  const dir = build(t, { "index.html": HTML(MAIN), "assets/main-abcd1234.js": "x".repeat(50) });
  const now = audit(dir);
  assert.deepEqual(audit(dir, { baseline: now }).problems, []);
  assert.deepEqual(checks(audit(dir, { baseline: { sizes: { initialJs: 1 } } })), ["grew"]);
});

test("allowed hosts pass", (t) => {
  const dir = build(t, { "index.html": HTML('<script src="//cdn.example/x.js"></script>') });
  assert.deepEqual(audit(dir, { allowHosts: ["cdn.example"] }).problems, []);
});

test("minified import forms are recognised", () => {
  const js = 'import a,{b as c}from"./1.js";import*as d from"./2.js";import"./3.js";export{e}from"./4.js";let f=import(`./5.js`),g="from \\"./no.js\\""';
  assert.deepEqual(references("x.js", js), [["./1.js", "initial"], ["./2.js", "initial"], ["./3.js", "initial"], ["./4.js", "initial"], ["./5.js", "lazy"]]);
});

test("bad usage", (t) => {
  assert.throws(() => audit(build(t, {})), UsageError);
  for (const argv of [[], ["a", "b"], ["a", "--max-growth", "lots"], ["a", "--nope"]]) assert.throws(() => parseOptions(argv), UsageError);
});
