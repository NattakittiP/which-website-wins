// Everything about one website in one load: five engines, accessible names from the browser, and the rendered contrast of every visible text element.
// Usage (started by 28_run_full.py): node 27_full_measure.cjs <node_modules> <node_modules of Alfa and QualWeb> <workdir with dist/> <out.jsonl>
// Reads one site id per line on stdin. Writes one record per site to out.jsonl and progress lines that start with @@ to stdout.
// Page conditions, engines and the measurement of one element come unchanged from 03_audit.cjs, 11_pixel_contrast.cjs and 14_pixel_census.cjs.
const fs = require("fs"), path = require("path"), crypto = require("crypto"), readline = require("readline"), { pathToFileURL } = require("url"), [N, N2, W, OUT] = process.argv.slice(2).map((p) => path.resolve(p));
const from = (file, stop, names) => new Function("require", "process", "__dirname", fs.readFileSync(path.join(__dirname, file), "utf8").split(stop)[0] + `\nreturn { ${names} };`)(require, { argv: ["", "", N, W, "0", "1", "", ""] }, __dirname);
const { A, SCALE, CORE, FULL, MINPX, FRAMES, SETTLED, INFO, PAINT, MEASURE, WAIT, outcomes, OWN, PICK } = from("14_pixel_census.cjs", "const EXTRA = 300", "A, SCALE, CORE, FULL, MINPX, FRAMES, SETTLED, INFO, PAINT, MEASURE, WAIT, outcomes, OWN, PICK");
const say = (o) => process.stdout.write("@@" + JSON.stringify(o) + "\n"), md5 = (s) => crypto.createHash("md5").update(s).digest("hex"), once = (s, a, b) => { if (s.split(a).length !== 2) throw new Error("source changed: " + a); return s.replace(a, b); };
const CHECK = 0.03, NEAR = 0.25; // share of group measurements repeated singly; distance from the threshold below which an element is always measured singly

// ---- group measurement: the same five pictures, taken once for all elements in view that do not touch each other
const STAY = "(" + once(INFO.toString(), 'e.scrollIntoView({ block: "center", inline: "center", behavior: "instant" });', "") + ")";
const UPPER = (i) => { const e = __el[i]; if (e && e.isConnected) { e.scrollIntoView({ block: "start", inline: "nearest", behavior: "instant" }); scrollBy({ top: -120, behavior: "instant" }); } }; // near the top but below a usual sticky header, so that the following elements are in view too
const GROUP = ([pending, stay]) => { const info = eval(stay), got = [], used = [];
  for (const i of pending) { const e = __el[i]; if (!e || !e.isConnected) continue; const q = e.getBoundingClientRect(); if (q.bottom < 0 || q.top > innerHeight || q.right < 0 || q.left > innerWidth || !q.width) continue;
    const f = info(i); if (!f.own || !f.box.length || f.clipText || /^(INPUT|TEXTAREA|SELECT)$/.test(e.tagName)) continue; const raw = []; for (const n of e.childNodes) if (n.nodeType === 3 && n.data.trim()) { const g = document.createRange(); g.selectNodeContents(n); raw.push(...g.getClientRects()); }
    if (raw.some((r) => r.width > 0.5 && (r.left < 0 || r.top < 0 || r.right > innerWidth || r.bottom > innerHeight))) continue;
    if (used.some((u) => f.box.some((b) => b[0] < u[2] && b[2] > u[0] && b[1] < u[3] && b[3] > u[1]))) continue; used.push(...f.box); got.push([i, f]); }
  return got; };
const PAINT_ALL = ([ids, c, paint]) => { const p = eval(paint); if (c === null) p([ids[0], null]); else for (const i of ids) p([i, c]); };
const CROPPED = "(" + MEASURE.toString().replace(/const px = async[^\n]*\n/, "const px = async (s) => s;\n") + ")"; if (/createImageBitmap/.test(CROPPED)) throw new Error("source changed: MEASURE");
const MEASURE_ALL = async ({ items, S, src, opt, shots }) => { const m = eval(src), crops = items.map(() => []), v = (window.__cv ||= new OffscreenCanvas(1, 1).getContext("2d", { willReadFrequently: true }));
  for (const s of shots) { const b = await createImageBitmap(await (await fetch("data:image/png;base64," + s)).blob(), { colorSpaceConversion: "none" }); v.canvas.width = b.width; v.canvas.height = b.height; v.drawImage(b, 0, 0); b.close(); items.forEach(({ x, y, w, h }, k) => crops[k].push([v.getImageData(x * S, y * S, w * S, h * S).data, w * S, h * S])); }
  const o = []; for (const [k, { boxes, opacity }] of items.entries()) { o.push(await m({ shots: crops[k], boxes, S, opacity, ...opt })); crops[k] = null; } return o; };
const frame = (f) => { const x = Math.floor(Math.min(...f.box.map((b) => b[0]))), y = Math.floor(Math.min(...f.box.map((b) => b[1]))); return { x, y, w: Math.min(480, Math.ceil(Math.max(...f.box.map((b) => b[2]))) - x), h: Math.min(200, Math.ceil(Math.max(...f.box.map((b) => b[3]))) - y) }; };
const slim = (it) => { for (const k of ["box", "sx", "sy", "own"]) delete it[k]; return it; };

// ---- independent values that do not use pictures
// Contrast calculated from the style sheet alone, for text without image, gradient, opacity or filter anywhere above it.
const FROM_CSS = () => { const c1 = new OffscreenCanvas(1, 1).getContext("2d", { willReadFrequently: true }), memo = {}, probe = document.createElement("i"); document.body.append(probe); const rgba = (c) => { if (memo[c]) return memo[c]; probe.style.color = ""; probe.style.color = `rgb(from ${c} r g b / alpha)`; const s = getComputedStyle(probe).color, v = (s.match(/-?[\d.]+(e-?\d+)?/g) || []).map(Number); const b = /^color\(srgb/.test(s) ? v.slice(0, 3).map((x) => Math.min(1, Math.max(0, x)) * 255) : v.slice(0, 3); return (memo[c] = [...b, v.length > 3 ? v[3] : 1]); };
  const over = (a, b) => a.slice(0, 3).map((x, k) => x * a[3] + b[k] * (1 - a[3])), lin = (v) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4, L = (c) => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]), out = [];
  for (const e of __el) { const layers = []; let ok = true; for (let p = e; p && ok; p = p.parentElement) { const s = getComputedStyle(p); if (s.backgroundImage !== "none" || +s.opacity < 1 || s.filter !== "none" || s.mixBlendMode !== "normal" || s.webkitBackgroundClip === "text" || (/absolute|fixed|sticky/.test(s.position) && p !== document.body)) ok = false; const c = rgba(s.backgroundColor); if (c[3] > 0) { layers.push(c); if (c[3] === 1) break; } }
    if (!ok) { out.push(null); continue; } let bg = [255, 255, 255]; for (const c of layers.reverse()) bg = over(c, bg); const s = getComputedStyle(e), fg = over(rgba(s.webkitTextFillColor || s.color), bg), a = L(fg), b = L(bg); out.push(Math.round(((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)) * 1e4) / 1e4); } probe.remove(); return out; };
const MARK = () => { for (const e of document.getElementsByTagName("*")) e.setAttribute("data-uid-7", __uid(e)); }, UNMARK = () => { for (const e of document.getElementsByTagName("*")) e.removeAttribute("data-uid-7"); };
// Accessible names that the browser itself computes and gives to screen readers.
const CONTROL = /^(button|link|textbox|searchbox|combobox|listbox|checkbox|radio|switch|slider|spinbutton|menuitem|tab|option|image|img)$/i;
async function names(page, cdp) { await cdp.send("DOM.enable"); await cdp.send("Accessibility.enable"); const { nodes } = await cdp.send("DOM.getFlattenedDocument", { depth: -1, pierce: false }), uid = new Map();
  for (const n of nodes) { const a = n.attributes || [], i = a.indexOf("data-uid-7"); if (i >= 0) uid.set(n.backendNodeId, +a[i + 1]); } const ax = (await cdp.send("Accessibility.getFullAXTree")).nodes, o = [];
  for (const n of ax) { const role = n.role && String(n.role.value); if (n.ignored || !role || !CONTROL.test(role) || !uid.has(n.backendDOMNodeId)) continue; o.push([uid.get(n.backendDOMNodeId), role, String((n.name && n.name.value) || "").trim().length]); }
  const how = await page.evaluate((ids) => { const m = new Map(); for (const e of document.getElementsByTagName("*")) m.set(__uid(e), e); return ids.map((u) => { const e = m.get(u); return [e.tagName, e.type || "", (e.labels && e.labels.length ? "L" : "") + (e.hasAttribute("aria-label") ? "A" : "") + (e.hasAttribute("aria-labelledby") ? "B" : "") + (e.title ? "T" : "") + (e.placeholder ? "P" : "") + (e.hasAttribute("alt") ? "I" : ""), e.checkVisibility({ opacityProperty: true, visibilityProperty: true }) ? 1 : 0, e.closest("[aria-hidden=true]") ? 1 : 0]; }); }, o.map((r) => r[0]));
  await cdp.send("Accessibility.disable"); await cdp.send("DOM.disable"); return o.map((r, i) => [...r, ...how[i]]); }

// ---- two further engines. Alfa reads the style sheets itself; rule types that it does not know make it drop the whole sheet, so it runs as shipped and once without those rules.
let alfa, alfaRules, toPage; async function loadAlfa() { const imp = (p) => import(pathToFileURL(path.join(N2, p, "dist/index.js")).href); [alfa, alfaRules, toPage] = [(await imp("@siteimprove/alfa-act")).Audit, [...(await imp("@siteimprove/alfa-rules")).default], (await imp("@siteimprove/alfa-playwright")).Playwright.toPage]; }
const uidOf = (t) => { let e = t; for (let k = 0; k < 3 && e; k++) { if (e.attribute) { const a = [...e.attribute("data-uid-7")][0]; if (a) return +a.value; } e = e.parent ? [...e.parent()][0] : null; } return -1; };
async function runAlfa(page) { const t = Date.now(), pg = await toPage(await page.evaluateHandle(() => window.document)), sheets = [...pg.document.style].map((s) => [...s.rules].length), rows = [];
  for (const o of await alfa.of(pg, alfaRules).evaluate()) { const oc = o.outcome, r = o.rule.uri.split("-").pop(); if (oc === "failed" || oc === "cantTell" || (oc === "passed" && r === "r69")) { const x = o.target; rows.push([r, oc === "failed" ? "F" : oc === "passed" ? "P" : "U", x && x.parent ? uidOf(x) : -1]); } } return { rows, sheets, ms: Date.now() - t }; }
const KNOWN = ["CSSStyleRule", "CSSMediaRule", "CSSSupportsRule", "CSSLayerBlockRule", "CSSLayerStatementRule", "CSSFontFaceRule", "CSSImportRule", "CSSKeyframesRule", "CSSKeyframeRule", "CSSNamespaceRule", "CSSPageRule", "CSSNestedDeclarations"];
const STRIP = (known) => { const cut = {}, walk = (s) => { for (let i = s.cssRules.length - 1; i >= 0; i--) { const r = s.cssRules[i], k = r.constructor.name; if (!known.includes(k)) { cut[k] = (cut[k] || 0) + 1; s.deleteRule(i); } else if (r.cssRules && r.cssRules.length && !/Keyframe/.test(k)) walk(r); } }; for (const s of document.styleSheets) try { walk(s); } catch (e) { if (e.name !== "SecurityError") throw e; cut.unreadable = (cut.unreadable || 0) + 1; } return cut; };
const QW = ["@qualweb/qw-page/dist/qw-page.bundle.js", "@qualweb/util/dist/__webpack/util.bundle.js", "@qualweb/locale/dist/locale.bundle.js", "@qualweb/act-rules/dist/__webpack/act.bundle.js"].map((p) => fs.readFileSync(path.join(N2, p), "utf8"));
const RUN_QW = () => { window.act = new ACTRulesRunner({}, { translate: {}, fallback: {} }).configure({}).test({}); const o = []; for (const [r, a] of Object.entries(act.getReport().assertions)) for (const s of a.results) { const oc = s.verdict === "failed" ? "F" : s.verdict === "warning" ? "U" : s.verdict === "passed" && r === "QW-ACT-R37" ? "P" : null; if (oc) for (const e of s.elements || []) { let u = -1; try { u = __uid(document.querySelector(e.pointer)); } catch {} o.push([r, oc, u]); } } return o; };

// Outcome of every axe-core rule on the page, for the score that Lighthouse builds from them.
const RULES_AXE = async () => { const r = await axe.run(document, { resultTypes: ["violations", "incomplete", "passes"] }); return Object.fromEntries([["F", r.violations], ["U", r.incomplete], ["P", r.passes]].map(([k, v]) => [k, v.map((x) => x.id)])); };

async function site(browser, helper, id) { let views = 0;
  const ctx = await browser.newContext({ ...A.VIEW.d, colorScheme: "light", bypassCSP: true, serviceWorkers: "block", locale: "en-US", timezoneId: "UTC" }), res = { site: id, items: [] }, t0 = Date.now(), lap = {}, mark = (k) => { lap[k] = Date.now() - t0; };
  try {
    const html = fs.readFileSync(path.join(W, "dist", id + ".html"), "utf8"); await ctx.addInitScript(A.INIT);
    await ctx.route("**/*", (r) => r.request().url() === "http://site.test/" ? r.fulfill({ contentType: "text/html; charset=utf-8", body: html }) : r.request().resourceType() === "image" ? r.fulfill({ contentType: "image/png", body: A.PNG }) : r.abort());
    const page = await ctx.newPage(); page.on("dialog", (d) => d.dismiss().catch(() => {})); await page.clock.setFixedTime(new Date(A.FIXED_TIME)); await page.goto("http://site.test/", { waitUntil: "load", timeout: 30000 }); await page.waitForTimeout(A.SETTLE);
    for (const e of ["axe", "ibm", "hcs"]) await page.evaluate(A.SRC[e] + ";0"); const h = parseInt(md5(id + "dlight0").slice(0, 6), 16) % 3, thin = (a, only) => Object.fromEntries(Object.entries(a).map(([e, v]) => [e, v.rows ? { rows: v.rows.filter((r) => !only || /contrast|1_4_3/.test(r[0])) } : v]));
    res.census = await page.evaluate(A.CENSUS); res.load = thin(await A.audits(page, A.ORDERS[h])); res.axe_rules = await page.evaluate(RULES_AXE); mark("load");
    await page.evaluate(async () => { for (let y = 0, i = 0; i < 40 && y < document.documentElement.scrollHeight; i++, y += innerHeight * 0.8) { scrollTo(0, y); await new Promise((r) => setTimeout(r, 120)); } scrollTo(0, 0); });
    await page.waitForTimeout(800); res.census_s = await page.evaluate(A.CENSUS); const a1 = await A.audits(page, A.ORDERS[h]); res.scroll = thin(a1); const bad = ["axe", "ibm", "hcs"].filter((e) => !a1[e].rows); if (bad.length) { res.engine_error = bad; for (const e of bad) a1[e].rows = []; }
    await page.evaluate(() => { window.__style = [...document.getElementsByTagName("*")].map((e) => [e, e.getAttribute("style")]); }); res.norm = await page.evaluate(A.NORMALISE); await page.waitForTimeout(150); const a2 = await A.audits(page, A.ORDERS[h]); res.rgb = thin(a2, true); for (const e of ["axe", "ibm", "hcs"]) if (!a2[e].rows) a2[e].rows = [];
    await page.evaluate(() => { for (const [e, v] of __style) v === null ? e.removeAttribute("style") : e.setAttribute("style", v); }); mark("engines");
    const cdp = await ctx.newCDPSession(page); await page.evaluate(MARK); const extra = async (k, f) => { try { res[k] = await A.limit(f(), 90000, k); } catch (x) { res[k] = { err: String(x.message).slice(0, 160) }; } };
    await extra("names", () => names(page, cdp)); await extra("alfa", () => runAlfa(page));
    await page.evaluate(UNMARK); for (const s of QW) await page.evaluate(s + ";0"); await extra("qw", async () => ({ rows: await page.evaluate(RUN_QW) })); mark("more engines");

    const shipped = outcomes(a1), rgb = outcomes(a2), flagged = [...new Set([...Object.entries(shipped), ...Object.entries(rgb)].filter(([, v]) => v.includes("F")).map(([u]) => +u))];
    await page.addStyleTag({ content: "*,*::before,*::after{transition:none!important;caret-color:transparent!important}" }); const own = await page.evaluate(OWN), uids = await page.evaluate(PICK, [...new Set([...flagged, ...own])]); res.own = own.length; res.lost = flagged.filter((u) => !uids.includes(u)).length;
    const css = await page.evaluate(FROM_CSS); await cdp.send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 800, deviceScaleFactor: SCALE, mobile: false }); await page.waitForTimeout(200);
    const shoot = async (clip) => (await cdp.send("Page.captureScreenshot", { format: "png", clip: { ...clip, scale: 1 }, optimizeForSpeed: true })).data, opt = { CORE, FULL, MINPX }, done = new Map(), n = uids.length; let last = 0;
    const tick = (force) => { if (force || Date.now() - last > 700) { last = Date.now(); say({ t: "el", site: id, done: done.size, n }); } }; tick(true);
    const single = async (i) => { const it = {}; try { for (let t = 0; t < 3; t++) { for (const k of ["why", "ratio"]) delete it[k]; await page.evaluate(FRAMES, true); await page.evaluate(INFO, i); await page.waitForTimeout(t ? 400 : WAIT); await page.evaluate(SETTLED); await page.evaluate(FRAMES, false); const f = await page.evaluate(INFO, i); Object.assign(it, f);
        if (f.gone) it.why = "element not found"; else if (!f.own) it.why = "no text of its own"; else if (!f.box.length) it.why = "no visible glyph pixel"; else { const c = frame(f), shots = []; for (const col of [null, "#000", "#fff", "transparent", null]) { await page.evaluate(PAINT, [i, col]); shots.push(await shoot({ x: c.x + f.sx, y: c.y + f.sy, width: c.w, height: c.h })); }
          Object.assign(it, await helper.evaluate(MEASURE, { shots, boxes: f.box.map((b) => [b[0] - c.x, b[1] - c.y, b[2] - c.x, b[3] - c.y]), S: SCALE, opacity: f.opacity, ...opt })); }
        if (!/picture changes|fully covered/.test(it.why || "") && !(it.moving && it.why === "no visible glyph pixel")) break; } /* moving text can be out of its frame for a moment */ } catch (x) { it.why = "error"; it.err = String(x.message).slice(0, 160); } return slim(it); };
    const pending = new Set(uids.keys()), alone = []; let job = Promise.resolve();   // the pictures of one view are evaluated while the next view is taken
    const evaluate = async (group, shots, x, y) => { const c = group.map(([, f]) => frame(f)); let m; try { m = await helper.evaluate(MEASURE_ALL, { shots, S: SCALE, src: CROPPED, opt, items: group.map(([, f], k) => ({ x: c[k].x - x, y: c[k].y - y, w: c[k].w, h: c[k].h, opacity: f.opacity, boxes: f.box.map((b) => [b[0] - c[k].x, b[1] - c[k].y, b[2] - c[k].x, b[3] - c[k].y]) })) }); } catch { return group.forEach(([k]) => alone.push([k, null])); }
      group.forEach(([k, f], q) => { const r = { ...f, ...m[q] }; if (r.why || Math.abs(r.ratio - r.thr) < NEAR || (r.p05 < r.thr) !== (r.p95 < r.thr)) return alone.push([k, r.why ? null : r.ratio]); r.how = "group"; done.set(k, slim(r)); if (parseInt(md5(id + "/" + uids[k]).slice(0, 6), 16) / 2 ** 24 < CHECK) alone.push([k, r.ratio, true]); }); };
    while (pending.size) { const i = pending.values().next().value;
      try { await page.evaluate(FRAMES, true); await page.evaluate(UPPER, i); await page.waitForTimeout(WAIT); await page.evaluate(SETTLED); await page.evaluate(FRAMES, false); const group = await page.evaluate(GROUP, [[...pending], STAY]);
        if (group.length) { views++; const ids = group.map((g) => g[0]), c = group.map(([, f]) => frame(f)), x = Math.min(...c.map((q) => q.x)), y = Math.min(...c.map((q) => q.y)), w = Math.max(...c.map((q) => q.x + q.w)) - x, hh = Math.max(...c.map((q) => q.y + q.h)) - y, shots = [], [{ sx, sy }] = [group[0][1]];
          for (const col of [null, "#000", "#fff", "transparent", null]) { await page.evaluate(PAINT_ALL, [ids, col, "(" + PAINT.toString() + ")"]); shots.push(await shoot({ x: x + sx, y: y + sy, width: w, height: hh })); }
          for (const k of ids) pending.delete(k); await job; job = evaluate(group, shots, x, y); }
      } catch (x) { await page.evaluate(PAINT, [i, null]).catch(() => {}); }
      if (pending.has(i)) { pending.delete(i); alone.push([i, null]); } tick(); }
    await job; alone.sort((p, q) => p[0] - q[0]);
    for (const [k, g, check] of alone) { const s = await single(k); if (check) done.get(k).again = s.why || s.ratio; else done.set(k, { ...s, how: "single", ...(g ? { group: g } : {}) }); tick(); }
    for (const [k, v] of [...done].sort((p, q) => p[0] - q[0])) { const u = uids[k]; res.items.push({ uid: u, s: shipped[u] || "---", r: rgb[u] || "---", css: css[k], ...v }); } tick(true); mark("pixels");
    await cdp.send("Emulation.clearDeviceMetricsOverride"); await page.evaluate(FRAMES, true); await page.evaluate(() => scrollTo(0, 0)); await page.evaluate(MARK); await extra("alfa_cut", () => page.evaluate(STRIP, KNOWN)); await extra("alfa_fixed", () => runAlfa(page)); mark("alfa without unknown rules");
  } catch (x) { res.err = String(x.message).replace(/\s+/g, " ").slice(0, 200); }
  res.lap = lap; res.views = views; res.ms = Date.now() - t0; await ctx.close().catch(() => {}); return res;
}

(async () => {
  await loadAlfa(); const open = async () => { const b = await A.chromium.launch({ channel: "chrome" }); return [b, await b.newPage()]; }; let [b, helper] = await open(), n = 0; say({ t: "ready" });
  for await (const line of readline.createInterface({ input: process.stdin })) { const id = line.trim(); if (!id) continue; if (++n % 10 === 0) { await b.close().catch(() => {}); [b, helper] = await open(); }
    let r; for (let t = 1; t <= 2; t++) { say({ t: "start", site: id, try: t }); r = await A.limit(site(b, helper, id), 3600000, "site").catch((x) => ({ site: id, items: [], err: x.message })); r.tries = t; if (!r.err && !r.items.some((i) => i.why === "error")) break; await b.close().catch(() => {}); [b, helper] = await open(); }
    fs.appendFileSync(OUT, JSON.stringify({ chrome: b.version(), ...r }) + "\n"); say({ t: "done", site: id, items: r.items.length, ms: r.ms, err: r.err }); }
  await b.close();
})();
