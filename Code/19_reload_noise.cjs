// Two more loads of every analysed site at the reference protocol, each with its own random seed and calendar date, to measure ordinary reload variation.
// Usage: node 19_reload_noise.cjs <node_modules> <workdir> <shard> <shards> <contrast_by_site.csv> <outPrefix>
// Page conditions and engines come unchanged from 03_audit.cjs; only the seed in INIT and the fixed date differ.
const fs = require("fs"), path = require("path"), crypto = require("crypto"), [LIST, OUT] = process.argv.slice(6);
const A = new Function("require", "process", fs.readFileSync(path.join(__dirname, "03_audit.cjs"), "utf8").split("async function load(")[0].replace(/^const fs = .*$/m, 'const fs = require("fs"), path = require("path"), zlib = require("zlib");') +
  "\nreturn { N, W, shard, shards, chromium, SRC, VIEW, SETTLE, ORDERS, PNG, INIT, CENSUS, limit, audits };")(require, process);
const DATE = ["2026-03-02T08:30:00Z", "2026-11-21T19:45:00Z"], hash = (s) => parseInt(crypto.createHash("md5").update(s).digest("hex").slice(0, 7), 16);
if (!A.INIT.includes("let s=1;")) throw new Error("seed not found in INIT");

async function load(browser, site, html, rep) {
  const ctx = await browser.newContext({ ...A.VIEW.d, colorScheme: "light", bypassCSP: true, serviceWorkers: "block", locale: "en-US", timezoneId: "UTC" }), seed = 1 + hash(site + "/seed/" + rep), rec = { site, rep, seed, date: DATE[rep] };
  try {
    await ctx.addInitScript(A.INIT.replace("let s=1;", `let s=${seed};`));
    await ctx.route("**/*", (r) => r.request().url() === "http://site.test/" ? r.fulfill({ contentType: "text/html; charset=utf-8", body: html }) : r.request().resourceType() === "image" ? r.fulfill({ contentType: "image/png", body: A.PNG }) : r.abort());
    const page = await ctx.newPage(); page.on("dialog", (d) => d.dismiss().catch(() => {})); await page.clock.setFixedTime(new Date(DATE[rep])); await page.goto("http://site.test/", { waitUntil: "load", timeout: 30000 }); await page.waitForTimeout(A.SETTLE);
    for (const e of ["axe", "ibm", "hcs"]) await page.evaluate(A.SRC[e] + ";0");
    rec.census = await page.evaluate(A.CENSUS); rec.load = await A.audits(page, A.ORDERS[hash(site + "/order/" + rep) % 3]);
  } catch (x) { rec.err = String(x.message).replace(/\s+/g, " ").slice(0, 200); }
  await ctx.close().catch(() => {}); return rec;
}

(async () => {
  const sites = [...new Set(fs.readFileSync(LIST, "utf8").trim().split(/\r?\n/).slice(1).map((l) => l.split(",")[0]))].sort().filter((_, i) => i % A.shards === A.shard), log = `${OUT}_${A.shard}.jsonl`;
  const seen = new Set(fs.existsSync(log) ? fs.readFileSync(log, "utf8").split("\n").filter(Boolean).map((l) => { const r = JSON.parse(l); return r.site + r.rep; }) : []), open = () => A.chromium.launch({ channel: "chrome" }); let b = await open(), n = 0;
  for (const s of sites) for (const rep of [0, 1]) { if (seen.has(s + rep)) continue; if (++n % 60 === 0) { await b.close(); b = await open(); }
    const html = fs.readFileSync(path.join(A.W, "dist", s + ".html"), "utf8"); let r;
    for (let t = 1; t <= 3; t++) { r = await A.limit(load(b, s, html, rep), 200000, "load").catch((x) => ({ site: s, rep, err: x.message })); r.tries = t; if (!r.err && Object.values(r.load).every((e) => e.rows)) break; await b.close().catch(() => {}); b = await open(); }
    fs.appendFileSync(log, JSON.stringify({ chrome: b.version(), ...r }) + "\n"); }
  await b.close();
})();
