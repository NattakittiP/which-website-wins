// Pictures for the check by people: the text as shipped, and the same text painted so that its contrast is exactly at the WCAG limit on the same background.
// Usage: node 38_human_crops.cjs <node_modules> <workdir with dist/> <candidates.csv: stratum,place,site,uid,ratio,thr> <outdir> <pictures per stratum>
// Page conditions, element numbers and the measurement come unchanged from 14_pixel_census.cjs. One browser, one page at a time.
const fs = require("fs"), path = require("path"), crypto = require("crypto"), [N, W, LIST, OUT] = process.argv.slice(2, 6).map((p) => path.resolve(p)), NEED = +process.argv[6], PAD = 14, SHOW = 2;
const { A, SCALE, CORE, FULL, MINPX, FRAMES, SETTLED, INFO, PAINT, MEASURE, WAIT, OWN, PICK } = new Function("require", "process", "__dirname", fs.readFileSync(path.join(__dirname, "14_pixel_census.cjs"), "utf8").split("const EXTRA = 300")[0] + "\nreturn { A, SCALE, CORE, FULL, MINPX, FRAMES, SETTLED, INFO, PAINT, MEASURE, WAIT, OWN, PICK };")(require, { argv: ["", "", N, W, "0", "1", "", ""] }, __dirname);
const lin = (v) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4, L = (c) => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]), ratio = (a, b) => (Math.max(L(a), L(b)) + 0.05) / (Math.min(L(a), L(b)) + 0.05);
// Colour between the background and black (or white, for light text) whose contrast is closest to the limit; null if even black or white stays below it.
const atLimit = (fg, bg, thr) => { const end = L(fg) < L(bg) ? 0 : 255, mix = (t) => bg.map((v) => Math.round(v + (end - v) * t)); if (ratio(mix(1), bg) < thr) return null; let a = 0, b = 1; for (let i = 0; i < 30; i++) { const m = (a + b) / 2; ratio(mix(m), bg) < thr ? (a = m) : (b = m); } return mix(b); };
if (Math.abs(ratio(atLimit([0, 0, 0], [255, 255, 255], 4.5), [255, 255, 255]) - 4.5) > 0.06 || atLimit([255, 255, 255], [255, 160, 0], 4.5) !== null) throw new Error("self-test of the reference colour");

// Words of other elements inside the text would inherit the paint, and "the text in the middle" would be unclear.
const INNER = () => [...__el[0].querySelectorAll("*")].filter((e) => [...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim())).length;

async function shot(browser, helper, c) {
  const ctx = await browser.newContext({ ...A.VIEW.d, colorScheme: "light", bypassCSP: true, serviceWorkers: "block", locale: "en-US", timezoneId: "UTC" }), id = c.site, t0 = Date.now(), lap = (k) => { if (process.env.LAP) console.log("  ", k, Date.now() - t0); };
  try {
    const html = fs.readFileSync(path.join(W, "dist", id + ".html"), "utf8"); await ctx.addInitScript(A.INIT);
    await ctx.route("**/*", (r) => r.request().url() === "http://site.test/" ? r.fulfill({ contentType: "text/html; charset=utf-8", body: html }) : r.request().resourceType() === "image" ? r.fulfill({ contentType: "image/png", body: A.PNG }) : r.abort());
    const page = await ctx.newPage(); page.on("dialog", (d) => d.dismiss().catch(() => {})); await page.clock.setFixedTime(new Date(A.FIXED_TIME)); await page.goto("http://site.test/", { waitUntil: "load", timeout: 30000 }); await page.waitForTimeout(A.SETTLE);
    for (const e of ["axe", "ibm", "hcs"]) await page.evaluate(A.SRC[e] + ";0"); const h = parseInt(crypto.createHash("md5").update(id + "dlight0").digest("hex").slice(0, 6), 16) % 3;
    await page.evaluate(async () => { for (let y = 0, i = 0; i < 40 && y < document.documentElement.scrollHeight; i++, y += innerHeight * 0.8) { scrollTo(0, y); await new Promise((r) => setTimeout(r, 120)); } scrollTo(0, 0); });
    lap("scrolled"); await page.waitForTimeout(800); await page.evaluate(A.CENSUS); await A.audits(page, A.ORDERS[h]); lap("audit 1");
    await page.evaluate(() => { window.__style = [...document.getElementsByTagName("*")].map((e) => [e, e.getAttribute("style")]); }); await page.evaluate(A.NORMALISE); await page.waitForTimeout(150); await A.audits(page, A.ORDERS[h]);
    await page.evaluate(() => { for (const [e, v] of __style) v === null ? e.removeAttribute("style") : e.setAttribute("style", v); });
    lap("audit 2"); await page.addStyleTag({ content: "*,*::before,*::after{transition:none!important;caret-color:transparent!important}" }); if ("BD".includes(c.stratum)) await page.evaluate(OWN); /* the census numbered these elements in this order */ if ((await page.evaluate(PICK, [+c.uid])).length !== 1) return { why: "element not found" };
    const cdp = await ctx.newCDPSession(page), dpr = (s) => cdp.send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 800, deviceScaleFactor: s, mobile: false }), grab = async (clip) => (await cdp.send("Page.captureScreenshot", { format: "png", clip: { ...clip, scale: 1 } })).data;
    await dpr(SCALE); await page.waitForTimeout(200); await page.evaluate(FRAMES, true); await page.evaluate(INFO, 0); await page.waitForTimeout(WAIT); await page.evaluate(SETTLED); await page.evaluate(FRAMES, false);
    const f = await page.evaluate(INFO, 0); if (f.gone || !f.own || !f.box.length) return { why: "no visible text" };
    const x = Math.floor(Math.min(...f.box.map((b) => b[0]))), y = Math.floor(Math.min(...f.box.map((b) => b[1]))), w = Math.min(480, Math.ceil(Math.max(...f.box.map((b) => b[2]))) - x), hh = Math.min(200, Math.ceil(Math.max(...f.box.map((b) => b[3]))) - y);
    const measure = async (col) => { const shots = []; for (const k of [col, "#000", "#fff", "transparent", col]) { await page.evaluate(PAINT, [0, k]); shots.push(await grab({ x: x + f.sx, y: y + f.sy, width: w, height: hh })); } await page.evaluate(PAINT, [0, null]); return helper.evaluate(MEASURE, { shots, boxes: f.box.map((b) => [b[0] - x, b[1] - y, b[2] - x, b[3] - y]), S: SCALE, CORE, FULL, MINPX, opacity: f.opacity }); };
    const m = await measure(null); if (m.why) return { why: m.why }; if (Math.abs(m.ratio / c.ratio - 1) > 0.02) return { why: "contrast differs from the census", ratio: m.ratio };
    if (await page.evaluate(INNER)) return { why: "other elements with words inside the text", ratio: m.ratio }; let want, r, col, paint, aim = +c.thr; for (let t = 0; t < 4; t++) { want = atLimit(m.fg, m.bg, aim); if (!want) return { why: "limit cannot be reached on this background", ratio: m.ratio }; paint = want.map((v, k) => Math.round((v - (1 - f.opacity) * m.bg[k]) / f.opacity)); if (paint.some((v) => v < 0 || v > 255)) return { why: "limit cannot be reached through the opacity", ratio: m.ratio };
    col = `rgb(${paint.join(",")})`; r = await measure(col); if (r.why || Math.abs(r.ratio / c.thr - 1) <= 0.03) break; aim *= c.thr / r.ratio; } /* a background with a gradient needs a second try */ if (r.why || Math.abs(r.ratio / c.thr - 1) > 0.03) return { why: "reference is not at the limit", ratio: m.ratio, ref: r.ratio };
    lap("measured"); await dpr(SHOW); await page.waitForTimeout(150); const x0 = Math.max(0, x - PAD), y0 = Math.max(0, y - PAD), clip = { x: x0 + f.sx, y: y0 + f.sy, width: Math.min(1280, x + w + PAD) - x0, height: Math.min(800, y + hh + PAD) - y0 };
    const own = await grab(clip); await page.evaluate(PAINT, [0, col]); const ref = await grab(clip); return { ratio: m.ratio, ref: r.ratio, fg: m.fg, bg: m.bg, paint, opacity: f.opacity, px: f.px, bold: f.bold, width: clip.width, height: clip.height, own, picture: ref };
  } catch (x) { return { why: "error", err: String(x.message).replace(/\s+/g, " ").slice(0, 200) }; } finally { await ctx.close().catch(() => {}); }
}
(async () => {
  const [head, ...l] = fs.readFileSync(LIST, "utf8").trim().split(/\r?\n/), cols = head.split(","), all = l.map((r) => Object.fromEntries(r.split(",").map((v, i) => [cols[i], v]))), log = path.join(OUT, "crops.jsonl"); fs.mkdirSync(OUT, { recursive: true });
  const done = fs.existsSync(log) ? fs.readFileSync(log, "utf8").split("\n").filter(Boolean).map((s) => JSON.parse(s)) : [], got = {}, seen = new Set(done.map((d) => d.site + d.uid)); for (const d of done) if (d.own) got[d.stratum] = (got[d.stratum] || 0) + 1;
  const shut = (b) => Promise.race([b.close().catch(() => {}), new Promise((f) => setTimeout(f, 5000))]); // closing can hang
  const open = async () => { const b = await A.chromium.launch({ channel: "chrome" }); return [b, await b.newPage()]; }; let [b, helper] = await open(), n = 0;
  for (const c of all) { if ((got[c.stratum] || 0) >= NEED || seen.has(c.site + c.uid)) continue; if (++n % 15 === 0) { await shut(b); [b, helper] = await open(); }
    let r = await A.limit(shot(b, helper, c), 120000, "site").catch((x) => ({ why: "error", err: x.message })); if (r.why === "error") { await shut(b); [b, helper] = await open(); r = await A.limit(shot(b, helper, c), 120000, "site").catch((x) => ({ why: "error", err: x.message })); }
    if (r.own) got[c.stratum] = (got[c.stratum] || 0) + 1; fs.appendFileSync(log, JSON.stringify({ ...c, census: +c.ratio, ...r }) + "\n"); console.log(JSON.stringify(got), c.stratum, c.place, r.why || "ok"); }
  await shut(b); console.log("FINISHED", JSON.stringify(got)); process.exit(0);
})();
