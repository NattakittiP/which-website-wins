// Does the rgb rewrite change the picture? Usage: node 06_pixel_check.cjs <node_modules> <workdir> <every nth site> <out.csv>
const [N, W, step, out] = process.argv.slice(2), fs = require("fs"), path = require("path"), { chromium } = require(path.join(N, "playwright-core"));
const src = fs.readFileSync(path.join(__dirname, "03_audit.cjs"), "utf8"), NORMALISE = src.match(/const NORMALISE = ([\s\S]*?return \{ changed, failed \}; \});/)[1];
(async () => { const b = await chromium.launch({ channel: "chrome" }), rows = ["site,changed,failed,share_pixels_over_2,max_diff,control_share,control_max"];
  const sites = fs.readdirSync(path.join(W, "dist")).sort().filter((_, i) => i % +step === 0);
  await Promise.all([0, 1, 2, 3].map(async (k) => { for (const f of sites.filter((_, i) => i % 4 === k)) { const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
    await p.route("**/*", (r) => r.request().url() === "http://site.test/" ? r.fulfill({ contentType: "text/html; charset=utf-8", body: fs.readFileSync(path.join(W, "dist", f), "utf8") }) : r.abort());
    await p.goto("http://site.test/"); await p.waitForTimeout(2500); await p.evaluate(() => document.getAnimations().forEach((a) => a.pause()));
    const a0 = await p.screenshot(); await p.waitForTimeout(200); const a = await p.screenshot(), n = await p.evaluate(`(${NORMALISE})()`); await p.waitForTimeout(200); const c = await p.screenshot();
    const q = await b.newPage(), diff = (x, y) => q.evaluate(async ([x, y]) => { const px = async (s) => { const m = await createImageBitmap(await (await fetch("data:image/png;base64," + s)).blob()), v = new OffscreenCanvas(m.width, m.height).getContext("2d"); v.drawImage(m, 0, 0); return v.getImageData(0, 0, m.width, m.height).data; };
      const A = await px(x), B = await px(y); let o = 0, mx = 0; for (let i = 0; i < A.length; i += 4) { const e = Math.max(Math.abs(A[i] - B[i]), Math.abs(A[i + 1] - B[i + 1]), Math.abs(A[i + 2] - B[i + 2])); if (e > 2) o++; if (e > mx) mx = e; } return [o / (A.length / 4), mx]; }, [x.toString("base64"), y.toString("base64")]), d = [...(await diff(a, c)), ...(await diff(a0, a))];
    rows.push([f.slice(0, -5), n.changed, n.failed, ...d].join()); await q.close(); await p.close(); } }));
  fs.writeFileSync(out, rows.join("\n") + "\n"); await b.close(); })();
