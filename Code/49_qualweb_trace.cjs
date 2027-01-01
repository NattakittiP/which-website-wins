// Why QualWeb fails text that the pixels pass: opens the pages of a sample of text elements again and writes down which background its rule QW-ACT-R37 used.
// Exploratory diagnosis. It measures no contrast and changes no record. Elements are found through the order of QualWeb's own report: a page is used only if the report is as long as the stored one, and every element carries its new outcome, so that the analysis can keep only repeated failures. A job with said = null (a page with known answers) traces every row.
// Usage: node 49_qualweb_trace.cjs <node_modules> <node_modules of Alfa and QualWeb> <workdir with dist/> <sample.jsonl from 50_qualweb_unsupported.py> <out.jsonl> [free GB]
// It gives way to other work: no page is opened while less than [free GB] of memory is free (default 2).
const fs = require("fs"), path = require("path"), os = require("os"), [N, N2, W, SAMPLE, OUT, FREE = "2"] = process.argv.slice(2);
const { A, QW } = new Function("require", "process", "__dirname", fs.readFileSync(path.join(__dirname, "27_full_measure.cjs"), "utf8").split("async function site(")[0] + "\nreturn { A, QW };")(require, { argv: ["", "", N, N2, W, "x"], stdout: process.stdout }, __dirname);
const TRACE = ({ want, said }) => {
  window.act = new ACTRulesRunner({}, { translate: {}, fallback: {} }).configure({}).test({});
  const row = []; for (const x of act.getReport().assertions["QW-ACT-R37"].results) { const o = x.verdict === "failed" ? "F" : x.verdict === "warning" ? "U" : x.verdict === "passed" ? "P" : null; if (o) for (const e of x.elements || []) row.push([o, x.resultCode, e.pointer]); }
  if (said === null) want = row.map((_, k) => [k, k]); else if (row.length !== said.length) return { differs: [row.length, said.length] };
  const probe = document.createElement("i"); document.body.append(probe); probe.style.cssText = "transition:none!important;animation:none!important"; // a page with transitions on every element would return a colour on its way
  const rgba = (c) => { probe.style.color = ""; probe.style.color = `rgb(from ${c} r g b / alpha)`; const s = getComputedStyle(probe).color, v = (s.match(/-?[\d.]+(e-?\d+)?/g) || []).map(Number), b = v.slice(0, 3).map((x) => /^color\(srgb/.test(s) ? Math.min(1, Math.max(0, x)) * 255 : x); return [...b, v.length > 3 ? v[3] : 1]; };
  const out = want.map(([u, k]) => { const e = document.querySelector(row[k][2]); const s = getComputedStyle(e), layers = []; let stop = "root";
    for (let p = e, d = 0; p; p = p.parentElement, d++) { const c = getComputedStyle(p); if (c.backgroundImage !== "none") { stop = d ? "picture or gradient above" : "own picture or gradient"; layers.push({ d, image: c.backgroundImage.slice(0, 600), clip: c.backgroundClip }); break; }
      const b = rgba(c.backgroundColor); if (b[3] > 0) { layers.push({ d, color: b, opacity: +c.opacity, written: c.backgroundColor }); if (b[3] === 1) { stop = "opaque"; break; } } }
    let op = 1, placed = false; for (let p = e; p; p = p.parentElement) { const c = getComputedStyle(p); op *= +c.opacity; if (/absolute|fixed|sticky/.test(c.position)) placed = true; }
    return { uid: u, outcome: row[k][0], code: row[k][1], text: said === null ? e.textContent.trim().slice(0, 60) : undefined, fg: rgba(s.color), written: s.color, px: parseFloat(s.fontSize), weight: s.fontWeight, opacity: +s.opacity, opacityAll: op, placed, layers, stop }; });
  probe.remove(); return out; };
const free = async (b) => { let shut = false; while (os.freemem() < FREE * 2 ** 30) { if (!shut) { await b.close(); shut = true; } await new Promise((q) => setTimeout(q, 5000)); } return shut ? A.chromium.launch({ channel: "chrome" }) : b; };
(async () => {
  const lines = (f) => fs.existsSync(f) ? fs.readFileSync(f, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l)) : [], done = new Set(lines(OUT).map((r) => r.site)); let b = await A.chromium.launch({ channel: "chrome" }), n = 0;
  for (const job of lines(SAMPLE)) { if (done.has(job.site)) continue; if (++n % 15 === 0) { await b.close(); b = await A.chromium.launch({ channel: "chrome" }); } b = await free(b);
    const r = { site: job.site, chrome: b.version() }, t = Date.now(), ctx = await b.newContext({ ...A.VIEW.d, colorScheme: "light", bypassCSP: true, serviceWorkers: "block", locale: "en-US", timezoneId: "UTC" });
    try { const html = fs.readFileSync(path.join(W, "dist", job.site + ".html"), "utf8"); await ctx.addInitScript(A.INIT);
      await ctx.route("**/*", (q) => q.request().url() === "http://site.test/" ? q.fulfill({ contentType: "text/html; charset=utf-8", body: html }) : q.request().resourceType() === "image" ? q.fulfill({ contentType: "image/png", body: A.PNG }) : q.abort());
      const page = await ctx.newPage(); page.on("dialog", (d) => d.dismiss().catch(() => {})); await page.clock.setFixedTime(new Date(A.FIXED_TIME)); await page.goto("http://site.test/", { waitUntil: "load", timeout: 30000 }); await page.waitForTimeout(A.SETTLE);
      await page.evaluate(async () => { for (let y = 0, i = 0; i < 40 && y < document.documentElement.scrollHeight; i++, y += innerHeight * 0.8) { scrollTo(0, y); await new Promise((q) => setTimeout(q, 120)); } scrollTo(0, 0); }); await page.waitForTimeout(800);
      for (const s of QW) await page.evaluate(s + ";0"); const x = await page.evaluate(TRACE, job); if (x.differs) r.differs = x.differs; else r.items = x;
    } catch (x) { r.err = String(x.message).slice(0, 200); }
    r.ms = Date.now() - t; await ctx.close().catch(() => {}); fs.appendFileSync(OUT, JSON.stringify(r) + "\n"); }
  await b.close(); console.log("done");
})();
