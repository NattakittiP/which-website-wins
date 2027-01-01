// Audit every built site under every page condition with three engines. One JSON line per (site, load).
// Usage: node 03_audit.cjs <node_modules> <workdir> <shard> <shards> [outPrefix]
// No network: the page is served from disk, images become one neutral PNG, everything else is refused.
const [N, W, shard, shards, prefix = "audit"] = [process.argv[2], process.argv[3], +process.argv[4], +process.argv[5], process.argv[6]];
const fs = require("fs"), path = require("path"), crypto = require("crypto"), zlib = require("zlib");
const { chromium } = require(path.join(N, "playwright-core"));
const read = (p) => fs.readFileSync(path.join(N, p), "utf8");
const SRC = { axe: read("axe-core/axe.min.js"), ibm: read("accessibility-checker-engine/ace.js"), hcs: read("html_codesniffer/build/HTMLCS.js") };

const VIEW = { d: { viewport: { width: 1280, height: 800 } }, m: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 } };
const SETTLE = 1500, FIXED_TIME = "2026-07-15T12:00:00Z", ORDERS = [["axe", "ibm", "hcs"], ["ibm", "hcs", "axe"], ["hcs", "axe", "ibm"]];

function png() { // 64x64 mid-grey PNG
  const crc = (b) => { let c = ~0; for (const x of b) { c ^= x; for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (0xedb88320 & -(c & 1)); } return ~c >>> 0; };
  const chunk = (t, d) => { const l = Buffer.alloc(4), c = Buffer.alloc(4), b = Buffer.concat([Buffer.from(t), d]); l.writeUInt32BE(d.length); c.writeUInt32BE(crc(b)); return Buffer.concat([l, b, c]); };
  const h = Buffer.alloc(13); h.writeUInt32BE(64, 0); h.writeUInt32BE(64, 4); h[8] = 8;
  const raw = Buffer.alloc(64 * 65, 128); for (let i = 0; i < 64; i++) raw[i * 65] = 0;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", h), chunk("IDAT", zlib.deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]);
}
const PNG = png();

const INIT = `(()=>{let s=1;Math.random=()=>{s=(s*16807)%2147483647;return s/2147483647};
 const ids=new WeakMap();let n=0;window.__uid=(e)=>{if(!e||e.nodeType!==1)return -1;if(!ids.has(e))ids.set(e,n++);return ids.get(e)};})()`;

// Each runner returns rows [rule, outcome, element uid, tag]; outcome F = definite failure, U = needs review, P = contrast evaluated and passed.
const RUN = {
  axe: async () => { const r = await axe.run(document, { elementRef: true, resultTypes: ["violations", "incomplete", "passes"] }), out = [];
    const add = (list, o, keep) => { for (const x of list) if (x.tags.some((t) => /^wcag\d/.test(t)) && keep(x)) for (const n of x.nodes) out.push([x.id, o, __uid(n.element), n.element ? n.element.tagName : ""]); };
    add(r.violations, "F", () => true); add(r.incomplete, "U", () => true); add(r.passes, "P", (x) => x.id === "color-contrast"); return out; },
  ibm: async () => { const r = await new ace.Checker().check(document, ["WCAG_2_2"]), out = [];
    for (const x of r.results) { const [lvl, val] = x.value, el = x.node && x.node.nodeType === 3 ? x.node.parentElement : x.node; let o = null;
      if (val === "PASS") { if (x.ruleId === "text_contrast_sufficient") o = "P"; } else o = lvl === "VIOLATION" && val === "FAIL" ? "F" : "U";
      if (o) out.push([x.ruleId, o, __uid(el), el && el.tagName ? el.tagName : ""]); } return out; },
  hcs: () => new Promise((done, bad) => { const t = setTimeout(() => bad(new Error("hcs timeout")), 60000); HTMLCS.process("WCAG2AA", document, () => { clearTimeout(t);
      done(HTMLCS.getMessages().filter((m) => m.type !== 3).map((m) => [m.code.replace("WCAG2AA.", ""), m.type === 1 ? "F" : "U", __uid(m.element), m.element && m.element.tagName ? m.element.tagName : ""])); }); }),
};

// Colour census of elements with their own visible text, and DOM size.
const CENSUS = () => { const syn = {}, all = document.body.getElementsByTagName("*"); let text = 0;
  const bg = (e) => { for (; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; if (!/rgba\(0, 0, 0, 0\)|transparent|\/ 0\)$/.test(c)) return c; } return "rgb()"; };
  const f = (c) => c.split("(")[0].replace("rgba", "rgb");
  for (const e of all) { if (["SCRIPT", "STYLE", "NOSCRIPT"].includes(e.tagName)) continue; if (![...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim())) continue;
    if (!e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue; text++; const k = f(getComputedStyle(e).color) + "|" + f(bg(e)); syn[k] = (syn[k] || 0) + 1; }
  return { dom: all.length, text, syn, height: document.documentElement.scrollHeight, overflow: document.documentElement.scrollWidth - innerWidth }; };

// Rewrite computed text and background colours as rgb(), leaving the picture unchanged up to 8-bit rounding.
const NORMALISE = () => { const probe = document.createElement("i"); probe.style.setProperty("transition", "none", "important"); document.body.append(probe); const cache = {};
  const conv = (c) => { if (c in cache) return cache[c]; probe.style.color = ""; probe.style.color = `rgb(from ${c} r g b / alpha)`; const m = getComputedStyle(probe).color.match(/-?[\d.]+(e-?\d+)?/g), v = m.map(Number);
    if (!/^color\(srgb/.test(getComputedStyle(probe).color)) return (cache[c] = null); const b = v.slice(0, 3).map((x) => Math.round(Math.min(1, Math.max(0, x)) * 255)); return (cache[c] = `rgba(${b.join(", ")}, ${v.length > 3 ? v[3] : 1})`); };
  let changed = 0, failed = 0; const todo = [];
  for (const e of [document.documentElement, document.body, ...document.body.getElementsByTagName("*")]) { if (e === probe) continue; const s = getComputedStyle(e), p = [];
    for (const k of ["color", "background-color"]) { const c = s.getPropertyValue(k); if (c && !/^rgba?\(/.test(c)) { const v = conv(c); v ? p.push([k, v]) : failed++; } } if (p.length) todo.push([e, p]); }
  for (const [e, p] of todo) { e.style.setProperty("transition", "none", "important"); for (const [k, v] of p) e.style.setProperty(k, v, "important"); changed++; } probe.remove(); return { changed, failed }; };

const limit = (p, ms, what) => { let t; return Promise.race([p, new Promise((_, r) => { t = setTimeout(() => r(new Error(what + " timeout")), ms); })]).finally(() => clearTimeout(t)); };
async function audits(page, order) { const res = {}; for (const e of order) { const t = Date.now(); try { res[e] = { rows: await limit(page.evaluate(RUN[e]), 60000, e) }; } catch (x) { res[e] = { err: String(x.message).slice(0, 160) }; } res[e].ms = Date.now() - t; } return res; }

async function load(browser, site, html, cond) {
  const [view, scheme, rep] = cond, ctx = await browser.newContext({ ...VIEW[view], colorScheme: scheme === "dark" ? "dark" : "light", bypassCSP: true, serviceWorkers: "block", locale: "en-US", timezoneId: "UTC" });
  const rec = { site, view, scheme, rep, t0: Date.now(), errors: 0 };
  try {
    await ctx.addInitScript(INIT); await ctx.route("**/*", (r) => { const q = r.request(), u = q.url();
      if (u === "http://site.test/") return r.fulfill({ contentType: "text/html; charset=utf-8", body: html });
      if (q.resourceType() === "image") return r.fulfill({ contentType: "image/png", body: PNG }); return r.abort(); });
    const page = await ctx.newPage(); page.on("pageerror", () => rec.errors++); page.on("dialog", (d) => d.dismiss().catch(() => {}));
    await page.clock.setFixedTime(new Date(FIXED_TIME)); await page.goto("http://site.test/", { waitUntil: "load", timeout: 30000 }); await page.waitForTimeout(SETTLE);
    for (const e of ["axe", "ibm", "hcs"]) await page.evaluate(SRC[e] + ";0");
    const h = parseInt(crypto.createHash("md5").update(site + view + scheme + rep).digest("hex").slice(0, 6), 16) % 3; rec.order = h; rec.census = await page.evaluate(CENSUS); rec.load = await audits(page, ORDERS[h]);
    if (rep === 0) {
      await limit(page.evaluate(async () => { for (let y = 0, i = 0; i < 40 && y < document.documentElement.scrollHeight; i++, y += innerHeight * 0.8) { scrollTo(0, y); await new Promise((r) => setTimeout(r, 120)); } scrollTo(0, 0); }), 20000, "scroll");
      await page.waitForTimeout(800); rec.census_s = await page.evaluate(CENSUS); rec.scroll = await audits(page, ORDERS[h]);
      rec.norm = await page.evaluate(NORMALISE); await page.waitForTimeout(150); const only = {}, a = await audits(page, ORDERS[h]);
      for (const e in a) only[e] = a[e].rows ? { ms: a[e].ms, rows: a[e].rows.filter((r) => /contrast|1_4_3/.test(r[0])) } : a[e]; rec.rgb = only;
    }
  } catch (x) { rec.err = String(x.message).replace(/\s+/g, " ").slice(0, 200); }
  rec.ms = Date.now() - rec.t0; delete rec.t0; await ctx.close().catch(() => {}); return rec;
}

(async () => {
  const dist = path.join(W, "dist"), log = path.join(W, `${prefix}_${shard}.jsonl`), seen = new Set();
  if (fs.existsSync(log)) for (const l of fs.readFileSync(log, "utf8").split("\n")) if (l) { const r = JSON.parse(l); seen.add([r.site, r.view, r.scheme, r.rep].join()); }
  const sites = fs.readdirSync(dist).filter((f) => f.endsWith(".html")).sort().filter((_, i) => i % shards === shard);
  let browser = await chromium.launch({ channel: "chrome" }), n = 0;
  for (const f of sites) { const site = f.slice(0, -5), html = fs.readFileSync(path.join(dist, f), "utf8"), conds = [["d", "light", 0], ["m", "light", 0], ["d", "light", 1]];
    if (/prefers-color-scheme:\s*dark/.test(html)) conds.push(["d", "dark", 0]);
    for (const c of conds) { if (seen.has([site, ...c].join())) continue;
      if (++n % 60 === 0 || !browser.isConnected()) { await browser.close().catch(() => {}); browser = await chromium.launch({ channel: "chrome" }); }
      let rec; for (let tries = 1; tries <= 3; tries++) { // a crashed or timed-out browser is an apparatus fault: repeat the load in a new browser, at most twice
        rec = await limit(load(browser, site, html, c), 400000, "load").catch((x) => ({ site, view: c[0], scheme: c[1], rep: c[2], err: String(x.message) })); rec.tries = tries;
        if (!/crash|has been closed|timeout/i.test([rec.err, ...["load", "scroll", "rgb"].flatMap((b) => Object.values(rec[b] || {}).map((e) => e.err))].join())) break;
        await browser.close().catch(() => {}); browser = await chromium.launch({ channel: "chrome" }); }
      fs.appendFileSync(log, JSON.stringify({ chrome: browser.version(), ...rec }) + "\n"); } }
  await browser.close();
})();
