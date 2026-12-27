import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, describe, test } from "node:test";
import { RISKY, UsageError, cleanUrl, isLoopback, parseOptions, renderReport, summarize, sweep } from "./ui-sweep.mjs";

const page = (name) => readFileSync(new URL(`fixtures/${name}.html`, import.meta.url));
const hits = [];
let server, base, dir;

before(async () => {
  dir = mkdtempSync(join(tmpdir(), "ui-sweep-"));
  server = createServer((req, res) => {
    hits.push(`${req.method} ${req.url}`);
    const name = { "/good": "good", "/bad": "bad", "/second": "good" }[req.url];
    res.writeHead(name ? 200 : 404, { "content-type": "text/html" });
    res.end(name ? page(name) : "");
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  base = `http://127.0.0.1:${server.address().port}`;
});
after(() => {
  server.close();
  rmSync(dir, { recursive: true, force: true });
});

describe("options and helpers", () => {
  test("remote explore needs explicit permission", () => {
    assert.throws(() => parseOptions(["https://example.com", "--explore"]), UsageError);
    assert.equal(parseOptions(["https://example.com", "--explore", "--allow-remote"]).explore, true);
    assert.equal(isLoopback("http://127.0.0.1.example.com"), false);
  });
  test("bad input is refused", () => {
    for (const argv of [[], ["nope"], ["file:///etc/hosts"], ["http://localhost", "--pages", "0"], ["http://localhost", "--viewports", "watch"], ["http://localhost", "--what"]])
      assert.throws(() => parseOptions(argv), UsageError, argv.join(" "));
  });
  test("query values never reach a report", () => {
    assert.equal(cleanUrl("https://a.test/x?token=SECRET#frag"), "https://a.test/x?token=…");
  });
  test("risky names", () => {
    for (const n of ["Delete", "Log out", "Pay now", "Submit order"]) assert.match(n, RISKY);
    for (const n of ["Play", "Next track", "Open details", "Postman"]) assert.doesNotMatch(n, RISKY);
  });
  test("findings merge, sort and honour the allow list", () => {
    const f = { check: "a", level: "minor", message: "m", page: "p" };
    const out = summarize([{ ...f, where: "x" }, { ...f, where: "y" }, { ...f, check: "b", level: "critical", where: "x" }], [{ check: "a", match: "m", reason: "known" }]);
    assert.deepEqual(out.map((o) => [o.check, o.where.length, o.allowed]), [["b", 1, undefined], ["a", 2, "known"]]);
  });
  test("page text is escaped in the report", () => {
    const f = { check: "x", level: "minor", message: "<script>1</script>", page: "p", where: ["w"] };
    const html = renderReport({ url: "u", verdict: "v", pages: [], views: 0, controls: {}, seconds: 0, notes: [], findings: [f], shots: [] });
    assert.ok(!html.includes("<script>1"));
  });
});

describe("in a real browser", { concurrency: true }, () => {
  const run = (path, ...more) => sweep(parseOptions([base + path, "--explore", "--out", join(dir, path.slice(1)), ...more]));

  test("a good page is clean and risky things are left alone", async () => {
    const r = await run("/good");
    assert.deepEqual(r.findings, []);
    assert.equal(r.controls.operated, 3);
    assert.ok(r.notes.some((n) => n.includes("Delete everything")) && r.notes.some((n) => n.includes("/logout")));
    assert.ok(!hits.includes("GET /logout"));
  });

  test("every seeded fault is found", async () => {
    const r = await run("/bad", "--viewports", "phone,desktop", "--schemes", "light");
    const found = new Set(r.findings.map((f) => f.check));
    for (const check of ["overflow-x", "broken-image", "http-error", "console-error", "page-error", "focus-hidden", "focus-invisible", "focus-trap", "axe:color-contrast", "write-blocked", "no-effect", "dialog-stuck"])
      assert.ok(found.has(check), `missed ${check}; found ${[...found]}`);
    assert.equal(r.pages.length, 2);
    assert.ok(r.failing > 0);
    assert.ok(!hits.some((h) => h.startsWith("POST")), "a write reached the server");
    assert.ok(!readFileSync(join(dir, "bad", "report.json"), "utf8").includes("SECRET"));
  });

  test("an unreachable site is an error, not a clean result", async () => {
    await assert.rejects(sweep(parseOptions(["http://127.0.0.1:9", "--out", join(dir, "none")])), UsageError);
  });
});
