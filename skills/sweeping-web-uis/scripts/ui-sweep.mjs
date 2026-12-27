#!/usr/bin/env node
// Sweep a web UI in a real browser and report what is broken. See ../SKILL.md.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { parseArgs } from "node:util";

export const VIEWPORTS = {
  phone: { width: 390, height: 844 },
  tablet: { width: 820, height: 1180 },
  desktop: { width: 1440, height: 900 },
};
export const LEVELS = ["info", "minor", "moderate", "serious", "critical"];
// Controls and links whose name suggests a lasting effect are never touched.
export const RISKY =
  /\b(delete|remove|destroy|erase|reset|clear|buy|pay|purchase|order|checkout|subscribe|send|submit|publish|post|share|invite|deploy|merge|approve|transfer|log ?out|sign ?out|unsubscribe|deactivate|cancel|stop|kill|shut ?down|restart)\b/i;

const HELP = `usage: ui-sweep <url> [options]
  --out DIR            report folder (default ui-sweep-report)
  --pages N            same-origin pages to visit, found by following links (default 5)
  --viewports LIST     phone,tablet,desktop (default all)
  --schemes LIST       light,dark (default both)
  --explore            also operate every control, with writes blocked
  --controls N         most controls to operate per page (default 80)
  --allow-remote       permit --explore on a host that is not loopback
  --allow FILE         JSON list of accepted findings: [{"check","match","reason"}]
  --storage-state FILE Playwright storage state for a signed-in session
  --fail-on LEVEL      ${LEVELS.join("|")} (default moderate)
  --workers N          pages open at once (default 4)
exit: 0 clean, 1 findings at or above --fail-on, 2 could not run`;

export class UsageError extends Error {}

export function isLoopback(url) {
  const host = new URL(url).hostname;
  return host === "localhost" || host.endsWith(".localhost") || host === "[::1]" || /^127(\.\d+){3}$/.test(host);
}

/** Drop query values and fragments: they can hold tokens. */
export function cleanUrl(raw) {
  try {
    const u = new URL(raw);
    if (u.protocol === "data:" || u.protocol === "blob:") return u.protocol;
    const keys = [...u.searchParams.keys()];
    return u.origin + u.pathname + (keys.length ? `?${keys.map((k) => `${k}=…`).join("&")}` : "");
  } catch {
    return String(raw).slice(0, 80);
  }
}

const cleanText = (s) => String(s).replace(/https?:\/\/[^\s"')]+/g, cleanUrl).replace(/\s+/g, " ").slice(0, 400);

export function parseOptions(argv) {
  let parsed;
  try {
    parsed = parseArgs({
      args: argv,
      allowPositionals: true,
      options: {
        out: { type: "string", default: "ui-sweep-report" },
        pages: { type: "string", default: "5" },
        viewports: { type: "string", default: Object.keys(VIEWPORTS).join(",") },
        schemes: { type: "string", default: "light,dark" },
        explore: { type: "boolean", default: false },
        controls: { type: "string", default: "80" },
        "allow-remote": { type: "boolean", default: false },
        allow: { type: "string" },
        "storage-state": { type: "string" },
        "fail-on": { type: "string", default: "moderate" },
        workers: { type: "string", default: "4" },
        help: { type: "boolean", default: false },
      },
    });
  } catch (e) {
    throw new UsageError(e.message);
  }
  const { values: v, positionals } = parsed;
  if (v.help) return { help: true };
  if (positionals.length !== 1) throw new UsageError("give exactly one URL");
  let url;
  try {
    url = new URL(positionals[0]).href;
  } catch {
    throw new UsageError(`not a URL: ${positionals[0]}`);
  }
  if (!/^https?:/.test(url)) throw new UsageError("only http and https URLs");
  const count = (name) => {
    const n = Number(v[name]);
    if (!Number.isInteger(n) || n < 1) throw new UsageError(`--${name} must be a positive whole number`);
    return n;
  };
  const list = (name, known) => {
    const items = v[name].split(",").filter(Boolean);
    const bad = items.find((i) => !known.includes(i));
    if (bad || !items.length) throw new UsageError(`--${name}: choose from ${known.join(", ")}`);
    return items;
  };
  if (!LEVELS.includes(v["fail-on"])) throw new UsageError(`--fail-on: choose from ${LEVELS.join(", ")}`);
  if (v.explore && !isLoopback(url) && !v["allow-remote"])
    throw new UsageError("--explore clicks things; on a remote host add --allow-remote, with the owner's permission");
  let allow = [];
  if (v.allow) {
    try {
      allow = JSON.parse(readFileSync(v.allow, "utf8"));
    } catch (e) {
      throw new UsageError(`--allow: ${e.message}`);
    }
    if (!Array.isArray(allow) || allow.some((a) => !a?.check || !a.reason?.trim()))
      throw new UsageError("--allow: every entry needs a check and a reason");
  }
  return {
    url, out: resolve(v.out), pages: count("pages"), viewports: list("viewports", Object.keys(VIEWPORTS)),
    schemes: list("schemes", ["light", "dark"]), explore: v.explore, controls: count("controls"),
    allow, storageState: v["storage-state"], failOn: v["fail-on"], workers: count("workers"),
  };
}

/** Merge the same problem seen in several places, apply the allow list, and sort worst first. */
export function summarize(raw, allow = []) {
  const byKey = new Map();
  for (const f of raw) {
    const key = JSON.stringify([f.check, f.page, f.target ?? "", f.message]);
    const seen = byKey.get(key);
    if (!seen) byKey.set(key, { ...f, where: [f.where] });
    else if (!seen.where.includes(f.where)) seen.where.push(f.where);
  }
  return [...byKey.values()]
    .map((f) => {
      const hit = allow.find((a) => a.check === f.check && `${f.target ?? ""} ${f.message}`.includes(a.match ?? ""));
      return hit ? { ...f, allowed: hit.reason } : f;
    })
    .sort((a, b) => LEVELS.indexOf(b.level) - LEVELS.indexOf(a.level) || a.check.localeCompare(b.check));
}

function loadDependency(name) {
  for (const base of [import.meta.url, pathToFileURL(join(process.cwd(), "package.json"))]) {
    try {
      return createRequire(base).resolve(name);
    } catch { /* try the next place */ }
  }
  throw new UsageError(`${name} is not installed; run: npm ci --prefix ${new URL(".", import.meta.url).pathname}`);
}

async function launch() {
  const { chromium } = createRequire(import.meta.url)(loadDependency("playwright-core"));
  const args = ["--mute-audio"];
  for (const options of [{ channel: "chrome", args }, { args }]) {
    try {
      return await chromium.launch(options);
    } catch { /* try the next browser */ }
  }
  throw new UsageError("no browser: install Google Chrome or run `npx playwright-core install chromium`");
}

async function pool(items, workers, job) {
  const queue = [...items];
  await Promise.all(
    Array.from({ length: Math.min(workers, queue.length) }, async () => {
      for (let item = queue.shift(); item !== undefined; item = queue.shift()) await job(item);
    }),
  );
}

/** Open a page that reports its own errors through `add`. */
async function openPage(browser, options, spec, add) {
  const context = await browser.newContext({
    viewport: VIEWPORTS[spec.viewport],
    colorScheme: spec.scheme,
    reducedMotion: "reduce",
    acceptDownloads: false,
    serviceWorkers: "block",
    ...(options.storageState ? { storageState: options.storageState } : {}),
  });
  const page = await context.newPage();
  page.on("pageerror", (e) => add("page-error", "critical", cleanText(e.message)));
  page.on("console", (m) => {
    // Failed loads are reported by the response handler with their URL.
    if (m.type() === "error" && !/^Failed to load resource/.test(m.text())) add("console-error", "serious", cleanText(m.text()));
  });
  page.on("response", (r) => {
    if (r.status() >= 400) add("http-error", r.status() >= 500 ? "critical" : "serious", `${r.status()} ${cleanUrl(r.url())}`);
  });
  page.on("requestfailed", (r) => {
    const why = r.failure()?.errorText ?? "";
    if (!/ERR_ABORTED|BLOCKED_BY_CLIENT/.test(why)) add("request-failed", "serious", `${why} ${cleanUrl(r.url())}`);
  });
  page.on("dialog", (d) => void d.dismiss().catch(() => {}));
  return { context, page };
}

async function visit(page, url) {
  await page.goto(url, { waitUntil: "load", timeout: 20_000 });
  await page.waitForLoadState("networkidle", { timeout: 2_500 }).catch(() => {}); // Live pages never go idle.
  await page.addStyleTag({ content: "*,*::before,*::after{transition:none!important;animation:none!important}" }).catch(() => {});
}

/** Runs in the page. Installs helpers used by the checks below. */
function installHelpers() {
  const visible = (el) => el.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && el.getClientRects().length > 0;
  const describe = (el) => {
    if (!el || el === document.body) return "body";
    const label = (el.getAttribute("aria-label") || el.innerText || el.getAttribute("title") || el.getAttribute("name") || "").trim().replace(/\s+/g, " ").slice(0, 60);
    const id = el.id ? `#${el.id}` : typeof el.className === "string" && el.className.trim() ? `.${el.className.trim().split(/\s+/)[0]}` : "";
    return `${el.tagName.toLowerCase()}${id}${label ? ` "${label}"` : ""}`;
  };
  const look = (el) => {
    const read = (node) => {
      const s = getComputedStyle(node);
      return [s.outlineStyle === "none" ? "" : s.outlineWidth + s.outlineColor + s.outlineStyle, s.boxShadow, s.borderColor, s.borderWidth, s.backgroundColor, s.color, s.textDecorationLine].join("|");
    };
    // A wrapper may draw the ring for its field.
    return read(el) + (el.parentElement ? read(el.parentElement) : "");
  };
  window.__sweep = { visible, describe, look };
}

function staticProblems() {
  const { visible, describe } = window.__sweep;
  const out = [];
  const extra = document.documentElement.scrollWidth - document.documentElement.clientWidth;
  if (extra > 1) {
    const wide = [...document.querySelectorAll("body *")].filter((e) => visible(e) && e.getBoundingClientRect().right > innerWidth + 1);
    out.push(["overflow-x", "serious", `page scrolls sideways by ${extra}px`, describe(wide.at(-1))]);
  }
  for (const img of document.images)
    if (visible(img) && img.complete && img.naturalWidth === 0) out.push(["broken-image", "serious", "image did not load", describe(img)]);
  if (!document.title.trim()) out.push(["no-title", "moderate", "page has no title", "head"]);
  if (!document.body.innerText.trim() && !document.querySelector("canvas,svg,img,video")) out.push(["blank-page", "critical", "nothing is rendered", "body"]);
  return out;
}

/** Tab through the page: every stop needs a visible focus style, and Tab must keep moving. */
async function keyboardWalk(page, add) {
  await page.evaluate(() => {
    document.activeElement?.blur?.();
    const looks = new WeakMap();
    for (const el of document.querySelectorAll("*")) if (el.tabIndex >= 0) looks.set(el, window.__sweep.look(el));
    window.__sweep.before = looks;
  });
  let repeats = 0;
  for (let i = 0; i < 120; i++) {
    await page.keyboard.press("Tab");
    const stop = await page.evaluate(() => {
      const s = window.__sweep;
      const el = document.activeElement;
      if (!el || el === document.body || el === document.documentElement) return null;
      const same = s.last === el;
      s.last = el;
      s.seen ??= new Set();
      const again = s.seen.has(el);
      s.seen.add(el);
      return { same, again, name: s.describe(el), shown: s.visible(el), plain: s.before.get(el) === s.look(el), frame: el.tagName === "IFRAME" };
    });
    if (!stop) return;
    if (stop.same && !stop.frame) {
      if (++repeats === 3) return add("focus-trap", "critical", "Tab does not leave this element", stop.name);
      continue;
    }
    repeats = 0;
    if (stop.again) return;
    if (!stop.shown) add("focus-hidden", "serious", "keyboard focus lands on something invisible", stop.name);
    else if (stop.plain && !stop.frame) add("focus-invisible", "serious", "no visible change when focused", stop.name);
  }
}

async function runAxe(page, axeSource, add) {
  await page.evaluate(axeSource);
  const violations = await page.evaluate(async () => {
    const r = await window.axe.run(document, { resultTypes: ["violations"], runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] });
    return r.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.map((n) => n.target.join(" ")) }));
  });
  for (const v of violations) {
    const more = v.nodes.length > 3 ? ` (and ${v.nodes.length - 3} more)` : "";
    add(`axe:${v.id}`, v.impact ?? "moderate", v.help, v.nodes.slice(0, 3).join(" , ") + more);
  }
}

const CONTROLS = "button,select,summary,input:not([type=hidden]):not([type=file]):not([type=password]),[role=button],[role=tab],[role=switch],[role=checkbox],[role=menuitem],[role=slider]";

function listControls(selector) {
  const { visible, describe } = window.__sweep;
  return [...document.querySelectorAll(selector)].map((el, index) => ({
    index, name: describe(el), usable: visible(el) && !el.disabled && el.getAttribute("aria-disabled") !== "true",
    submit: Boolean(el.form && el.type === "submit"),
  })).filter((c) => c.usable);
}

/** Operate one control on a fresh page. Non-GET requests are blocked and reported, not sent. */
async function operate(page, control, add) {
  const el = page.locator(CONTROLS).nth(control.index);
  const kind = await el.evaluate((e) => (e.tagName === "SELECT" ? "select" : e.tagName === "INPUT" ? e.type : e.getAttribute("role") === "slider" ? "range" : "click"));
  await page.evaluate(() => {
    const s = window.__sweep;
    s.changes = 0;
    new MutationObserver((l) => (s.changes += l.length)).observe(document, { subtree: true, childList: true, attributes: true, characterData: true });
    for (const name of ["scroll", "play", "pause", "fullscreenchange"]) document.addEventListener(name, () => s.changes++, true);
  });
  const url = page.url();
  try {
    if (kind === "select") {
      for (const value of await el.evaluate((e) => [...e.options].filter((o) => !o.disabled).map((o) => o.value))) {
        await el.selectOption(value, { timeout: 2_000 });
        await page.waitForTimeout(60);
      }
    } else if (kind === "range") {
      await el.focus();
      for (const key of ["ArrowRight", "ArrowLeft", "End", "Home"]) await page.keyboard.press(key);
    } else if (["click", "checkbox", "radio", "button", "submit", "image", "reset", "color"].includes(kind)) {
      await el.click({ timeout: 2_000 });
    } else {
      await el.fill(kind === "number" ? "7" : /date|time|month|week/.test(kind) ? "" : "zz <b>test</b>", { timeout: 2_000 });
    }
  } catch (e) {
    const covered = /intercepts pointer events/.test(e.message);
    return add(covered ? "control-covered" : "control-stuck", "serious", covered ? "something covers this control" : cleanText(e.message.split("\n")[0]), control.name);
  }
  await page.waitForTimeout(250);
  if (page.url() !== url) return;
  const after = await page.evaluate(() => ({ changes: window.__sweep?.changes, modal: Boolean(document.querySelector("dialog:modal")) })).catch(() => ({ changes: 1 }));
  if (kind === "click" && after.changes === 0) add("no-effect", "info", "clicking changed nothing that could be detected", control.name);
  for (const [check, level, message, target] of await page.evaluate(staticProblems).catch(() => []))
    add(check, level, `${message} after using ${control.name}`, target);
  if (after.modal) {
    await page.keyboard.press("Escape");
    await page.waitForTimeout(80);
    if (await page.evaluate(() => Boolean(document.querySelector("dialog:modal")))) add("dialog-stuck", "serious", "Escape does not close the dialog", control.name);
  }
}

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

export function renderReport(r) {
  const row = (f) => `<tr class="${f.allowed ? "ok" : f.level}"><td>${f.level}</td><td>${esc(f.check)}</td><td>${esc(f.message)}<br><code>${esc(f.target ?? "")}</code>${f.allowed ? `<br><i>Accepted: ${esc(f.allowed)}</i>` : ""}</td><td>${esc(f.page)}<br><small>${esc(f.where.join(", "))}</small></td></tr>`;
  return `<!doctype html><html lang="en"><meta charset="utf-8"><title>UI sweep</title><style>
:root{color-scheme:light dark}body{font:15px/1.5 system-ui;margin:2rem auto;max-width:1200px;padding:0 1rem}table{border-collapse:collapse;width:100%}td,th{padding:.5rem;text-align:left;vertical-align:top;border-bottom:1px solid #8886}
.critical td:first-child,.serious td:first-child{color:#d33;font-weight:700}.ok{opacity:.6}.shots{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:1rem}img{width:100%;border:1px solid #8886}code{word-break:break-all}</style>
<h1>UI sweep: ${esc(r.url)}</h1><p>${esc(r.verdict)}</p><p>${r.pages.length} pages, ${r.views} views, ${r.controls.operated} controls operated in ${r.seconds}s.</p>
${r.notes.length ? `<h2>Not covered</h2><ul>${r.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : ""}
<h2>Findings</h2>${r.findings.length ? `<table><tr><th>Level<th>Check<th>What<th>Where</tr>${r.findings.map(row).join("")}</table>` : "<p>None.</p>"}
<h2>Screenshots</h2><div class="shots">${r.shots.map((s) => `<figure><a href="${esc(s.file)}"><img loading="lazy" src="${esc(s.file)}" alt=""></a><figcaption>${esc(s.label)}</figcaption></figure>`).join("")}</div></html>`;
}

export async function sweep(options, log = () => {}) {
  const started = Date.now();
  const axeSource = readFileSync(loadDependency("axe-core"), "utf8");
  const browser = await launch();
  const raw = [];
  const shots = [];
  const notes = [];
  const origin = new URL(options.url).origin;
  mkdirSync(join(options.out, "shots"), { recursive: true });
  const adder = (page, where) => (check, level, message, target) => raw.push({ check, level, message, target, page: cleanUrl(page), where });

  try {
    // Find pages breadth-first through same-origin links.
    const pages = [options.url];
    const known = new Set([options.url.replace(/#.*/, "")]);
    let beyond = 0;
    for (let i = 0; i < pages.length; i++) {
      const { context, page } = await openPage(browser, options, { viewport: "desktop", scheme: "light" }, () => {});
      try {
        await visit(page, pages[i]);
        const links = await page.evaluate(() => [...document.querySelectorAll("a[href]")].filter((a) => !a.hasAttribute("download")).map((a) => ({ href: a.href, name: a.innerText })));
        for (const { href, name } of links) {
          const bare = href.replace(/#.*/, "");
          if (!href.startsWith(`${origin}/`) || known.has(bare)) continue;
          known.add(bare);
          if (RISKY.test(name) || RISKY.test(new URL(bare).pathname.replace(/[-_/]/g, " "))) notes.push(`link not followed because of its name: ${cleanUrl(bare)}`);
          else if (pages.length < options.pages) pages.push(bare);
          else beyond++;
        }
      } catch (e) {
        if (i === 0) throw new UsageError(`cannot open ${cleanUrl(options.url)}: ${cleanText(e.message.split("\n")[0])}`);
      } finally {
        await context.close();
      }
    }
    if (beyond) notes.push(`${beyond} more pages were found; raise --pages to include them`);

    const views = pages.flatMap((url, n) => options.viewports.flatMap((viewport) => options.schemes.map((scheme) => ({ url, n, viewport, scheme }))));
    const plans = [];
    await pool(views, options.workers, async (v) => {
      const where = `${v.viewport} ${v.scheme}`;
      const add = adder(v.url, where);
      const { context, page } = await openPage(browser, options, v, add);
      try {
        await visit(page, v.url);
        await page.evaluate(installHelpers);
        const file = `shots/${v.n + 1}-${v.viewport}-${v.scheme}.png`;
        await page.screenshot({ path: join(options.out, file), fullPage: true });
        shots.push({ file, label: `${cleanUrl(v.url)}, ${where}` });
        for (const p of await page.evaluate(staticProblems)) add(...p);
        await runAxe(page, axeSource, add);
        if (options.explore && v.viewport === options.viewports.at(-1) && v.scheme === options.schemes[0]) {
          const all = await page.evaluate(listControls, CONTROLS);
          const safe = all.filter((c) => !RISKY.test(c.name) && !c.submit);
          for (const c of all) if (!safe.includes(c)) notes.push(`control not operated because of its name or role: ${c.name}`);
          if (safe.length > options.controls) notes.push(`${safe.length - options.controls} controls not operated on ${cleanUrl(v.url)}; raise --controls`);
          plans.push(...safe.slice(0, options.controls).map((control) => ({ ...v, control })));
        }
        await keyboardWalk(page, add);
      } catch (e) {
        add("sweep-failed", "critical", cleanText(e.message.split("\n")[0]));
      } finally {
        await context.close();
      }
      log(`viewed ${cleanUrl(v.url)} ${where}`);
    });

    let operated = 0;
    await pool(plans, options.workers, async (v) => {
      const add = adder(v.url, `operating ${v.control.name}`);
      let acting = false;
      const { context, page } = await openPage(browser, options, v, (...f) => acting && add(...f));
      try {
        await context.route("**/*", (route) => {
          const q = route.request();
          if (!["GET", "HEAD", "OPTIONS"].includes(q.method())) {
            add("write-blocked", "info", `blocked ${q.method()} ${cleanUrl(q.url())}`, v.control.name);
            return route.abort("blockedbyclient");
          }
          if (q.isNavigationRequest() && !q.url().startsWith(origin)) return route.abort("blockedbyclient");
          return route.continue();
        });
        await context.routeWebSocket("**/*", (ws) => {
          const server = ws.connectToServer();
          ws.onMessage((m) => (acting ? add("write-blocked", "info", "blocked a WebSocket message", v.control.name) : server.send(m)));
        });
        await visit(page, v.url);
        await page.evaluate(installHelpers);
        acting = true;
        await operate(page, v.control, add);
        operated++;
      } catch (e) {
        add("sweep-failed", "serious", cleanText(e.message.split("\n")[0]), v.control.name);
      } finally {
        acting = false;
        await context.close();
      }
    });
    if (plans.length) log(`operated ${operated} controls`);

    const findings = summarize(raw, options.allow);
    const bad = findings.filter((f) => !f.allowed && LEVELS.indexOf(f.level) >= LEVELS.indexOf(options.failOn));
    const result = {
      url: cleanUrl(options.url), pages: pages.map(cleanUrl), views: views.length,
      controls: { planned: plans.length, operated }, seconds: Math.round((Date.now() - started) / 100) / 10,
      failing: bad.length, verdict: bad.length ? `${bad.length} findings at ${options.failOn} or above` : `No findings at ${options.failOn} or above`,
      notes: [...new Set(notes)], findings, shots: shots.sort((a, b) => a.file.localeCompare(b.file)),
    };
    writeFileSync(join(options.out, "report.json"), JSON.stringify(result, null, 2));
    writeFileSync(join(options.out, "report.html"), renderReport(result));
    return result;
  } finally {
    await browser.close();
  }
}

async function main() {
  try {
    const options = parseOptions(process.argv.slice(2));
    if (options.help) return console.log(HELP);
    if (options.storageState && !existsSync(options.storageState)) throw new UsageError(`no such file: ${options.storageState}`);
    const r = await sweep(options, (m) => console.error(m));
    for (const f of r.findings) console.log(`${f.allowed ? "accepted" : f.level}\t${f.check}\t${f.message}\t${f.target ?? ""}\t[${f.where.join("; ")}]`);
    for (const n of r.notes) console.log(`note\t${n}`);
    console.log(`${r.verdict}. ${r.views} views, ${r.controls.operated}/${r.controls.planned} controls, ${r.seconds}s. ${join(options.out, "report.html")}`);
    process.exitCode = r.failing ? 1 : 0;
  } catch (e) {
    console.error(`ui-sweep: ${e instanceof UsageError ? e.message : e.stack}`);
    process.exitCode = 2;
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) await main();
