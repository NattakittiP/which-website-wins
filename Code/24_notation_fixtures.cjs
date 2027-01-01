// Which CSS colour notations each engine can read. Same colours, different notation, in the text or in the background, with known contrast.
// Usage: node 24_notation_fixtures.cjs <node_modules> <out.csv>
const fs = require("fs"), path = require("path"), [N, OUT] = process.argv.slice(2);
const A = new Function("require", "process", fs.readFileSync(path.join(__dirname, "03_audit.cjs"), "utf8").split("async function load(")[0] + "\nreturn { chromium, SRC, INIT, VIEW, audits, NORMALISE };")(require, { argv: ["", "", N, ".", "0", "1"] });
const pct = (c) => parseInt(c.slice(1, 3), 16) / 2.55;   // all fixture colours are greys
const NOTE = { "named or hex": (c) => c, "hsl()": (c) => `hsl(0, 0%, ${pct(c)}%)`, "hwb()": (c) => `hwb(0 ${pct(c)}% ${100 - pct(c)}%)`, "rgb(), alpha 0.99": (c) => c + "fc", "oklch()": (c) => `oklch(from ${c} l c h)`, "oklab()": (c) => `oklab(from ${c} l a b)`, "lch()": (c) => `lch(from ${c} l c h)`, "lab()": (c) => `lab(from ${c} l a b)`, "color(srgb)": (c) => `color(from ${c} srgb r g b)`, "color-mix(in srgb)": (c) => `color-mix(in srgb, ${c}, ${c})`, "color-mix(in oklab)": (c) => `color-mix(in oklab, ${c}, ${c})` };
// text, background, which one carries the notation, true outcome under WCAG 1.4.3 at 16 px
const CASES = [["#999999", "#ffffff", "text", "F"], ["#333333", "#ffffff", "text", "P"], ["#222222", "#555555", "background", "F"], ["#eeeeee", "#222222", "background", "P"]];
const lum = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((x) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)).reduce((s, x, i) => s + x * [0.2126, 0.7152, 0.0722][i], 0);
(async () => {
  const cells = []; for (const [n, f] of Object.entries(NOTE)) for (const [t, b, where, truth] of CASES) cells.push({ n, t, b, where, truth, fg: where === "text" ? f(t) : t, bg: where === "background" ? f(b) : b });
  for (const c of cells) { const [x, y] = [lum(c.t), lum(c.b)].sort((p, q) => q - p); c.ratio = (x + 0.05) / (y + 0.05); if ((c.ratio < 4.5 ? "F" : "P") !== c.truth) throw new Error("wrong expected outcome"); }
  const html = `<!doctype html><html lang="en"><title>t</title><meta name="viewport" content="width=device-width"><body style="background:#ffffff"><main>${cells.map((c, i) => `<div style="background-color:${c.bg};padding:8px"><p id="c${i}" style="color:${c.fg};font-size:16px">Sample text ${i}</p></div>`).join("")}</main></body></html>`;
  const b = await A.chromium.launch({ channel: "chrome" }), ctx = await b.newContext(A.VIEW.d); await ctx.addInitScript(A.INIT); await ctx.route("**/*", (r) => r.fulfill({ contentType: "text/html", body: html }));
  const p = await ctx.newPage(); await p.goto("http://site.test/"); for (const e of ["axe", "ibm", "hcs"]) await p.evaluate(A.SRC[e] + ";0");
  const read = async () => { const ids = await p.evaluate((n) => [...Array(n).keys()].map((i) => { const e = document.getElementById("c" + i), s = getComputedStyle(e); return [__uid(e), s.color, getComputedStyle(e.parentElement).backgroundColor]; }), cells.length), r = await A.audits(p, ["axe", "ibm", "hcs"]);
    return ids.map(([u, fg, bg]) => ({ fg, bg, ...Object.fromEntries(["axe", "ibm", "hcs"].map((e) => [e, r[e].rows.filter((x) => x[2] === u && /contrast|1_4_3\.G18/.test(x[0])).map((x) => x[1] + (e === "hcs" ? ":" + x[0].split("G18.")[1] : "")).join("+") || "none"])) })); };
  const a = await read(); await p.evaluate(A.NORMALISE); const z = await read(); await b.close();
  const q = (s) => `"${s}"`, rows = cells.map((c, i) => [q(c.n), c.where, c.truth, c.ratio.toFixed(4), q(c.where === "text" ? a[i].fg : a[i].bg), a[i].axe, a[i].ibm, a[i].hcs, z[i].axe, z[i].ibm, z[i].hcs].join());
  fs.writeFileSync(OUT, "notation,notation_in,true_outcome,true_ratio,computed_value,axe,ibm,hcs,axe_as_rgb,ibm_as_rgb,hcs_as_rgb\n" + rows.join("\n") + "\n"); console.log(rows.join("\n"));
})();
