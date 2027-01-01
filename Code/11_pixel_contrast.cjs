// Measure WCAG contrast of sampled text elements from rendered pixels.
// Usage: node 11_pixel_contrast.cjs <node_modules> <workdir> <shard> <shards> <sample.csv> <outPrefix>
// The page is loaded and audited in the same way as the reference load of 03_audit.cjs, so that element numbers match; the original colours are then restored and measured.
const fs = require("fs"), path = require("path"), crypto = require("crypto"), [SAMPLE, OUT] = process.argv.slice(6);
const A = new Function("require", "process", fs.readFileSync(path.join(__dirname, "03_audit.cjs"), "utf8").split("async function load(")[0].replace(/^const fs = .*$/m, 'const fs = require("fs"), path = require("path"), zlib = require("zlib");') +
  "\nreturn { N, W, shard, shards, chromium, SRC, VIEW, SETTLE, FIXED_TIME, ORDERS, PNG, INIT, CENSUS, NORMALISE, limit, audits };")(require, process);
const SCALE = 4, CORE = 0.99, FULL = 0.9, MINPX = 20;

const LOCATE = (uids) => { const m = new Map(); for (const e of document.getElementsByTagName("*")) m.set(__uid(e), e); window.__el = uids.map((u) => String(u)[0] === "#" ? document.querySelector(u) : m.get(+u)); };
const SETTLED = () => { for (const a of document.getAnimations()) { try { const t = a.effect && a.effect.getComputedTiming(); t && t.endTime !== Infinity ? a.finish() : a.pause(); } catch { a.pause(); } } };
// Script-driven animation is held while the pictures are taken and released between elements.
const FRAMES = (run) => { if (!window.__raf) { window.__raf = window.requestAnimationFrame; window.__held = []; } if (run) { window.requestAnimationFrame = __raf; for (const f of __held.splice(0)) __raf.call(window, f); } else window.requestAnimationFrame = (f) => { __held.push(f); return 0; }; };
// Scroll to the element and return its own text boxes, size, weight and flags.
const INFO = (i) => { const e = __el[i]; if (!e || !e.isConnected) return { gone: true };
  e.scrollIntoView({ block: "center", inline: "center", behavior: "instant" }); const s = getComputedStyle(e), field = /^(INPUT|TEXTAREA|SELECT)$/.test(e.tagName), rects = [];
  if (field) rects.push(e.getBoundingClientRect()); else for (const n of e.childNodes) if (n.nodeType === 3 && n.data.trim()) { const g = document.createRange(); g.selectNodeContents(n); rects.push(...g.getClientRects()); }
  const up = []; for (let p = e; p; p = p.parentElement) up.push(p); const px = parseFloat(s.fontSize), bold = +s.fontWeight >= 700, ctl = e.closest("label")?.control;
  const box = rects.map((r) => [Math.max(0, r.left), Math.max(0, r.top), Math.min(innerWidth, r.right), Math.min(innerHeight, r.bottom)]).filter((r) => r[2] - r[0] > 0.5 && r[3] - r[1] > 0.5);
  return { tag: e.tagName, own: rects.length > 0, box, sx: scrollX, sy: scrollY, px, bold, thr: px >= 24 || (bold && px >= 18.66) ? 3 : 4.5, color: s.color, opacity: up.reduce((o, p) => o * +getComputedStyle(p).opacity, 1),
    disabled: !!e.closest(":disabled,[aria-disabled=true]") || !!(ctl && ctl.disabled), ariaHidden: !!e.closest("[aria-hidden=true]"), clipText: up.some((p) => getComputedStyle(p).webkitBackgroundClip === "text"),
    bgImage: up.some((p) => getComputedStyle(p).backgroundImage !== "none"), moving: document.getAnimations().some((a) => a.effect && a.effect.target && a.effect.target.contains(e)), pictograph: /\p{Extended_Pictographic}/u.test(field ? "" : [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.data).join("")) }; };
// Paint only the element's own text: null = as shipped, or a colour. "transparent" also removes backgrounds that are clipped to text.
const PAINT = ([i, c]) => { const e = __el[i], hit = [e]; if (c === "transparent") for (let p = e; p; p = p.parentElement) if (getComputedStyle(p).webkitBackgroundClip === "text") hit.push(p);
  if (c === null) { for (const [p, v] of window.__was || []) v === null ? p.removeAttribute("style") : p.setAttribute("style", v); window.__was = null; return; }
  if (!window.__was) window.__was = []; for (const p of new Set(hit)) if (!__was.some((w) => w[0] === p)) __was.push([p, p.getAttribute("style")]);
  e.style.setProperty("-webkit-text-fill-color", c, "important"); if (c === "transparent") for (const p of hit.slice(1)) p.style.setProperty("background", "none", "important"); };
// Compare five pictures: shipped, black text, white text, no text, shipped again. Pixels fully covered by a glyph give the text colour; the same pixels without text give the background.
const MEASURE = async ({ shots, boxes, S, CORE, FULL, MINPX, opacity }) => {
  const px = async (s) => { const m = await createImageBitmap(await (await fetch("data:image/png;base64," + s)).blob(), { colorSpaceConversion: "none" }), v = new OffscreenCanvas(m.width, m.height).getContext("2d", { willReadFrequently: true }); v.drawImage(m, 0, 0); return [v.getImageData(0, 0, m.width, m.height).data, m.width, m.height]; };
  const [[A, w, h], [K], [Wh], [T], [Z]] = await Promise.all(shots.map(px)), inside = new Uint8Array(w * h), cov = new Float32Array(w * h); let max = 0, visible = 0, unstable = 0;
  for (const [a, b, c, d] of boxes) for (let y = Math.max(0, Math.floor(b * S)); y < Math.min(h, Math.ceil(d * S)); y++) for (let x = Math.max(0, Math.floor(a * S)); x < Math.min(w, Math.ceil(c * S)); x++) inside[y * w + x] = 1;
  for (let p = 0, i = 0; p < w * h; p++, i += 4) if (inside[p]) { cov[p] = (Wh[i] - K[i] + Wh[i + 1] - K[i + 1] + Wh[i + 2] - K[i + 2]) / 765; if (cov[p] > max) max = cov[p];
    if (Math.max(Math.abs(A[i] - T[i]), Math.abs(A[i + 1] - T[i + 1]), Math.abs(A[i + 2] - T[i + 2])) > 2) visible++; }
  const lin = (v) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4, L = (D, i) => 0.2126 * lin(D[i]) + 0.7152 * lin(D[i + 1]) + 0.0722 * lin(D[i + 2]), r = [], f = [], g = [];
  for (let p = 0, i = 0; p < w * h; p++, i += 4) if (inside[p] && max > 0.02 && cov[p] >= CORE * max) { const a = L(A, i), b = L(T, i); r.push((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)); f.push([A[i], A[i + 1], A[i + 2]]); g.push([T[i], T[i + 1], T[i + 2]]);
    if (Math.max(Math.abs(A[i] - Z[i]), Math.abs(A[i + 1] - Z[i + 1]), Math.abs(A[i + 2] - Z[i + 2])) > 2) unstable++; }
  const out = { max, visible, core: r.length }; if (max <= 0.02) return { ...out, why: visible ? "glyph ignores text colour" : "no visible glyph pixel" };
  if (max < FULL * opacity || r.length < MINPX) return { ...out, why: "no fully covered pixel" }; if (unstable / r.length > 0.05) return { ...out, why: "picture changes" };
  const o = [...r.keys()].sort((a, b) => r[a] - r[b]), at = (q) => o[Math.round(q * (o.length - 1))]; return { ...out, ratio: r[at(0.5)], p05: r[at(0.05)], p95: r[at(0.95)], fg: f[at(0.5)], bg: g[at(0.5)] }; };

async function site(browser, helper, id, want) {
  const ctx = await browser.newContext({ ...A.VIEW.d, colorScheme: "light", bypassCSP: true, serviceWorkers: "block", locale: "en-US", timezoneId: "UTC" }), res = { site: id, items: [] };
  try {
    const html = fs.readFileSync(path.join(A.W, "dist", id + ".html"), "utf8"); await ctx.addInitScript(A.INIT);
    await ctx.route("**/*", (r) => r.request().url() === "http://site.test/" ? r.fulfill({ contentType: "text/html; charset=utf-8", body: html }) : r.request().resourceType() === "image" ? r.fulfill({ contentType: "image/png", body: A.PNG }) : r.abort());
    const page = await ctx.newPage(); page.on("dialog", (d) => d.dismiss().catch(() => {})); await page.clock.setFixedTime(new Date(A.FIXED_TIME)); await page.goto("http://site.test/", { waitUntil: "load", timeout: 30000 }); await page.waitForTimeout(A.SETTLE);
    for (const e of ["axe", "ibm", "hcs"]) await page.evaluate(A.SRC[e] + ";0");
    const h = parseInt(crypto.createHash("md5").update(id + "dlight0").digest("hex").slice(0, 6), 16) % 3; await page.evaluate(A.CENSUS); await A.audits(page, A.ORDERS[h]);
    await page.evaluate(async () => { for (let y = 0, i = 0; i < 40 && y < document.documentElement.scrollHeight; i++, y += innerHeight * 0.8) { scrollTo(0, y); await new Promise((r) => setTimeout(r, 120)); } scrollTo(0, 0); });
    await page.waitForTimeout(800); await page.evaluate(A.CENSUS); const arm = { scroll: await A.audits(page, A.ORDERS[h]) };
    await page.evaluate(() => { window.__style = [...document.getElementsByTagName("*")].map((e) => [e, e.getAttribute("style")]); }); await page.evaluate(A.NORMALISE); await page.waitForTimeout(150); arm.rgb = await A.audits(page, A.ORDERS[h]);
    await page.evaluate(() => { for (const [e, v] of __style) v === null ? e.removeAttribute("style") : e.setAttribute("style", v); });
    await page.addStyleTag({ content: "*,*::before,*::after{transition:none!important;caret-color:transparent!important}" }); await page.evaluate(LOCATE, want.map((w) => w.uid));
    const cdp = await ctx.newCDPSession(page); await cdp.send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 800, deviceScaleFactor: SCALE, mobile: false }); await page.waitForTimeout(200);
    for (let i = 0; i < want.length; i++) { const w = want[i], it = { arm: w.arm, stratum: w.stratum, uid: w.uid };
      if (arm[w.arm]) it.again = Object.fromEntries(["axe", "ibm", "hcs"].map((e) => [e, (arm[w.arm][e].rows || []).filter((r) => String(r[2]) === w.uid)]));
      try { for (let t = 0; t < 3; t++) { for (const k of ["why", "ratio"]) delete it[k]; await page.evaluate(FRAMES, true); await page.evaluate(INFO, i); await page.waitForTimeout(250); await page.evaluate(SETTLED); await page.evaluate(FRAMES, false); const f = await page.evaluate(INFO, i); Object.assign(it, f);
        if (f.gone) it.why = "element not found"; else if (!f.own) it.why = "no text of its own"; else if (!f.box.length) it.why = "no visible glyph pixel"; else {
          const x = Math.floor(Math.min(...f.box.map((b) => b[0]))), y = Math.floor(Math.min(...f.box.map((b) => b[1]))), clip = { x: x + f.sx, y: y + f.sy, width: Math.min(480, Math.ceil(Math.max(...f.box.map((b) => b[2]))) - x), height: Math.min(200, Math.ceil(Math.max(...f.box.map((b) => b[3]))) - y), scale: 1 }, shots = [];
          for (const c of [null, "#000", "#fff", "transparent", null]) { await page.evaluate(PAINT, [i, c]); shots.push((await cdp.send("Page.captureScreenshot", { format: "png", clip, optimizeForSpeed: true })).data); }
          Object.assign(it, await helper.evaluate(MEASURE, { shots, boxes: f.box.map((b) => [b[0] - x, b[1] - y, b[2] - x, b[3] - y]), S: SCALE, CORE, FULL, MINPX, opacity: f.opacity })); }
        if (!/picture changes|fully covered/.test(it.why || "")) break; }
        delete it.box; delete it.sx; delete it.sy; } catch (x) { it.why = "error"; it.err = String(x.message).slice(0, 160); }
      res.items.push(it); }
  } catch (x) { res.err = String(x.message).replace(/\s+/g, " ").slice(0, 200); }
  await ctx.close().catch(() => {}); return res;
}

(async () => {
  const want = {}; const [head, ...lines] = fs.readFileSync(SAMPLE, "utf8").trim().split(/\r?\n/), col = head.split(","); for (const l of lines) { const v = Object.fromEntries(l.split(",").map((x, i) => [col[i], x])); (want[v.site] ||= []).push(v); }
  const log = `${OUT}_${A.shard}.jsonl`, seen = new Set(fs.existsSync(log) ? fs.readFileSync(log, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l).site) : []), open = async () => { const b = await A.chromium.launch({ channel: "chrome" }); return [b, await b.newPage()]; };
  let [b, helper] = await open(), n = 0;
  for (const id of Object.keys(want).sort().filter((_, i) => i % A.shards === A.shard)) { if (seen.has(id)) continue; if (++n % 40 === 0) { await b.close(); [b, helper] = await open(); }
    let r; for (let t = 1; t <= 3; t++) { r = await A.limit(site(b, helper, id, want[id]), 400000, "site").catch((x) => ({ site: id, items: [], err: x.message })); r.tries = t; if (!r.err) break; await b.close().catch(() => {}); [b, helper] = await open(); }
    fs.appendFileSync(log, JSON.stringify({ chrome: b.version(), ...r }) + "\n"); }
  await b.close();
})();
