// Audit a page and measure every flagged text element, or every visible text element, from rendered pixels.
// Usage: node 14_pixel_census.cjs <node_modules> <workdir> <shard> <shards> <sites.csv: site,mode> <outPrefix>
// mode "union": elements that any engine fails for contrast, with colours as shipped or as rgb. mode "all": the same plus at most 300 randomly chosen other elements with visible text of their own.
// Measurement functions come unchanged from 11_pixel_contrast.cjs, page conditions and engines from 03_audit.cjs.
const fs = require("fs"), path = require("path"), crypto = require("crypto"), [LIST, OUT] = process.argv.slice(6);
const { A, SCALE, CORE, FULL, MINPX, FRAMES, SETTLED, INFO, PAINT, MEASURE } = new Function("require", "process", "__dirname", fs.readFileSync(path.join(__dirname, "11_pixel_contrast.cjs"), "utf8").split("async function site(")[0] + "\nreturn { A, SCALE, CORE, FULL, MINPX, FRAMES, SETTLED, INFO, PAINT, MEASURE };")(require, process, __dirname);
const WAIT = 120, IS = { axe: (r) => r === "color-contrast", ibm: (r) => r === "text_contrast_sufficient", hcs: (r) => /1_4_3\.G(18|145)\.Fail/.test(r) }; // same mapping as rules.py
// uid -> "FP-": strongest contrast outcome per engine (F failure, U review, P pass, - none)
const outcomes = (res) => { const o = {}; ["axe", "ibm", "hcs"].forEach((e, k) => { for (const [r, oc, u] of res[e].rows) if (u >= 0 && IS[e](r)) { const q = (o[u] ||= ["-", "-", "-"]); if ("-PUF".indexOf(oc) > "-PUF".indexOf(q[k])) q[k] = oc; } }); return Object.fromEntries(Object.entries(o).map(([u, q]) => [u, q.join("")])); };
const OWN = () => [...document.body.getElementsByTagName("*")].filter((e) => !/^(SCRIPT|STYLE|NOSCRIPT)$/.test(e.tagName) && [...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim()) && e.checkVisibility({ opacityProperty: true, visibilityProperty: true })).map((e) => __uid(e));
const PICK = (want) => { const f = new Set(want); window.__el = [...document.getElementsByTagName("*")].filter((e) => f.has(__uid(e))); return __el.map((e) => __uid(e)); };
const EXTRA = 300, key = (id, u) => crypto.createHash("md5").update(id + "/" + u).digest("hex"); // fixed random order per site

async function site(browser, helper, id, mode) {
  const ctx = await browser.newContext({ ...A.VIEW.d, colorScheme: "light", bypassCSP: true, serviceWorkers: "block", locale: "en-US", timezoneId: "UTC" }), res = { site: id, mode, items: [] }, t0 = Date.now();
  try {
    const html = fs.readFileSync(path.join(A.W, "dist", id + ".html"), "utf8"); await ctx.addInitScript(A.INIT);
    await ctx.route("**/*", (r) => r.request().url() === "http://site.test/" ? r.fulfill({ contentType: "text/html; charset=utf-8", body: html }) : r.request().resourceType() === "image" ? r.fulfill({ contentType: "image/png", body: A.PNG }) : r.abort());
    const page = await ctx.newPage(); page.on("dialog", (d) => d.dismiss().catch(() => {})); await page.clock.setFixedTime(new Date(A.FIXED_TIME)); await page.goto("http://site.test/", { waitUntil: "load", timeout: 30000 }); await page.waitForTimeout(A.SETTLE);
    for (const e of ["axe", "ibm", "hcs"]) await page.evaluate(A.SRC[e] + ";0"); const h = parseInt(crypto.createHash("md5").update(id + "dlight0").digest("hex").slice(0, 6), 16) % 3;
    await page.evaluate(async () => { for (let y = 0, i = 0; i < 40 && y < document.documentElement.scrollHeight; i++, y += innerHeight * 0.8) { scrollTo(0, y); await new Promise((r) => setTimeout(r, 120)); } scrollTo(0, 0); });
    await page.waitForTimeout(800); res.census = await page.evaluate(A.CENSUS); const shipped = outcomes(await A.audits(page, A.ORDERS[h]));
    await page.evaluate(() => { window.__style = [...document.getElementsByTagName("*")].map((e) => [e, e.getAttribute("style")]); }); await page.evaluate(A.NORMALISE); await page.waitForTimeout(150); const rgb = outcomes(await A.audits(page, A.ORDERS[h]));
    await page.evaluate(() => { for (const [e, v] of __style) v === null ? e.removeAttribute("style") : e.setAttribute("style", v); });
    const flagged = [...new Set([...Object.entries(shipped), ...Object.entries(rgb)].filter(([, v]) => v.includes("F")).map(([u]) => +u))], count = (o) => [0, 1, 2].map((k) => Object.values(o).filter((v) => v[k] === "F").length); res.fails = { scroll: count(shipped), rgb: count(rgb) };
    await page.addStyleTag({ content: "*,*::before,*::after{transition:none!important;caret-color:transparent!important}" }); const other = mode === "all" ? (await page.evaluate(OWN)).filter((u) => !flagged.includes(u)) : []; res.others = other.length;
    const uids = await page.evaluate(PICK, [...flagged, ...other.sort((a, b) => (key(id, a) < key(id, b) ? -1 : 1)).slice(0, EXTRA)]); res.lost = flagged.filter((u) => !uids.includes(u)).length;
    const cdp = await ctx.newCDPSession(page); await cdp.send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 800, deviceScaleFactor: SCALE, mobile: false }); await page.waitForTimeout(200);
    for (let i = 0; i < uids.length; i++) { const it = { uid: uids[i], s: shipped[uids[i]] || "---", r: rgb[uids[i]] || "---" };
      try { for (let t = 0; t < 3; t++) { for (const k of ["why", "ratio"]) delete it[k]; await page.evaluate(FRAMES, true); await page.evaluate(INFO, i); await page.waitForTimeout(t ? 400 : WAIT); await page.evaluate(SETTLED); await page.evaluate(FRAMES, false); const f = await page.evaluate(INFO, i); Object.assign(it, f);
        if (f.gone) it.why = "element not found"; else if (!f.own) it.why = "no text of its own"; else if (!f.box.length) it.why = "no visible glyph pixel"; else {
          const x = Math.floor(Math.min(...f.box.map((b) => b[0]))), y = Math.floor(Math.min(...f.box.map((b) => b[1]))), clip = { x: x + f.sx, y: y + f.sy, width: Math.min(480, Math.ceil(Math.max(...f.box.map((b) => b[2]))) - x), height: Math.min(200, Math.ceil(Math.max(...f.box.map((b) => b[3]))) - y), scale: 1 }, shots = [];
          for (const c of [null, "#000", "#fff", "transparent", null]) { await page.evaluate(PAINT, [i, c]); shots.push((await cdp.send("Page.captureScreenshot", { format: "png", clip, optimizeForSpeed: true })).data); }
          Object.assign(it, await helper.evaluate(MEASURE, { shots, boxes: f.box.map((b) => [b[0] - x, b[1] - y, b[2] - x, b[3] - y]), S: SCALE, CORE, FULL, MINPX, opacity: f.opacity })); }
        if (!/picture changes|fully covered/.test(it.why || "")) break; }
        for (const k of ["box", "sx", "sy", "own"]) delete it[k]; } catch (x) { it.why = "error"; it.err = String(x.message).slice(0, 160); }
      res.items.push(it); }
  } catch (x) { res.err = String(x.message).replace(/\s+/g, " ").slice(0, 200); }
  res.ms = Date.now() - t0; await ctx.close().catch(() => {}); return res;
}

(async () => {
  const list = fs.readFileSync(LIST, "utf8").trim().split(/\r?\n/).slice(1).map((l) => l.split(",")), log = `${OUT}_${A.shard}.jsonl`, open = async () => { const b = await A.chromium.launch({ channel: "chrome" }); return [b, await b.newPage()]; };
  const seen = new Set(fs.existsSync(log) ? fs.readFileSync(log, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l).site) : []); let [b, helper] = await open(), n = 0;
  for (const [id, mode] of list.filter((_, i) => i % A.shards === A.shard)) { if (seen.has(id)) continue; if (++n % 25 === 0) { await b.close(); [b, helper] = await open(); }
    let r; for (let t = 1; t <= 3; t++) { r = await A.limit(site(b, helper, id, mode), 2400000, "site").catch((x) => ({ site: id, mode, items: [], err: x.message })); r.tries = t; if (!r.err && !r.items.some((i) => i.why === "error")) break; await b.close().catch(() => {}); [b, helper] = await open(); }
    fs.appendFileSync(log, JSON.stringify({ chrome: b.version(), ...r }) + "\n"); }
  await b.close();
})();
