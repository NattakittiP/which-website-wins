// Visit public home pages and measure them like the websites of the study.
// Usage (started by 40_public_run.py): node 39_public_measure.cjs <node_modules> <node_modules of Alfa and QualWeb> <out.jsonl> <rules as JSON>
// stdin: one job per line, {"place", "domain", "full"}. out.jsonl: one record per job, without domain, title or text. stdout: progress lines that start with @@.
// The measurement itself is the function site() of 27_full_measure.cjs. The differences are the replacements below. If script 27 changes, this script stops.
const fs = require("fs"), path = require("path"), crypto = require("crypto"), readline = require("readline");
const [N, N2, OUT] = process.argv.slice(2, 5).map((p) => path.resolve(p)), RULES = JSON.parse(process.argv[5]);
const PAGE_LIMIT = 30 * 60 * 1000;
const hash = (s) => crypto.createHash("sha256").update(s).digest("hex").slice(0, 32);

// ---- robots.txt (RFC 9309): may a program without a name of its own open the home page?
function allowsHome(text) {
  let agents = [], inRules = false, best = null;
  for (const line of text.split(/\r\n|\r|\n/)) {
    const m = line.replace(/#.*/, "").match(/^\s*(user-agent|allow|disallow)\s*:\s*(.*?)\s*$/i); if (!m) continue;
    const key = m[1].toLowerCase(), value = m[2];
    if (key === "user-agent") { if (inRules) { agents = []; inRules = false; } agents.push(value.toLowerCase()); continue; }
    inRules = true; if (!agents.includes("*") || !value) continue;
    const pattern = "^" + value.split("*").map((s) => s.replace(/[.+?^${}()|[\]\\]/g, "\\$&")).join(".*").replace(/\\\$$/, "$");
    if (!new RegExp(pattern).test("/")) continue;
    const allow = key === "allow"; if (!best || value.length > best.length || (value.length === best.length && allow)) best = { allow, length: value.length };
  }
  return !best || best.allow;
}

// ---- is this a normal page? Decided from the answer, the title, the words and the number of text elements, before any engine runs
const ADULT = /porn|xxx|hentai|xvideo|xhamster|sexcam|camgirl|\bmilf\b|\bnudes?\b|\bescorts?\b/i;
const BLOCK = /just a moment|attention required|access (to this page has been )?denied|are you a (robot|human)|(verify|confirm) (that )?you are (a )?human|captcha|checking your browser|request (blocked|rejected)|pardon our interruption|unusual traffic|security check|enable javascript and cookies|bot verification/i;
const PARKED = /domain (name )?(is |may be )?(available )?for sale|buy this domain|this domain (is|has|was)|domain (has )?expired|parked (free|domain)|welcome to nginx|apache2? .{0,20}default page|default web ?page|web server.{0,20}default|^index of \/|coming soon|under construction|account (has been )?suspended/i;
const PARKING_HOST = /(^|\.)(sedo|hugedomains|dan|afternic|godaddy|bodis|parkingcrew|above|undeveloped)\.com$/;
function reasonAgainst({ status, host, type, title, words, rating, elements }) {
  if (status >= 400) return [401, 403, 429, 503].includes(status) ? "refuses automated visits" : "answers with an error";
  if (!/html/.test(type)) return "no HTML page";
  if (ADULT.test(title) || ADULT.test(host) || /adult|mature|rta-5042/i.test(rating)) return "adult site";
  if (BLOCK.test(title) || (elements < 50 && BLOCK.test(words))) return "refuses automated visits";
  if (PARKING_HOST.test(host) || PARKED.test(title) || (elements < 50 && PARKED.test(words))) return "parked or empty domain";
  if (elements < RULES.minText) return "too little text";
  return null;
}
const LOOK = () => {
  const say = (e) => `${e.id} ${e.getAttribute("class") || ""} ${(e.innerText || "").slice(0, 2000)}`; let cover = 0;   // share of the view under the largest consent banner, also one inside an open shadow root
  const all = (root) => [...root.querySelectorAll("*")].flatMap((e) => (e.shadowRoot ? [e, ...all(e.shadowRoot)] : [e]));
  for (const e of document.body ? all(document.body) : []) {
    if (!/fixed|sticky/.test(getComputedStyle(e).position) && e.tagName !== "DIALOG") continue; if (!e.checkVisibility({ opacityProperty: true, visibilityProperty: true }) || !/cookie|consent|gdpr|onetrust|didomi|usercentrics/i.test(say(e))) continue;
    const q = e.getBoundingClientRect(), w = Math.min(q.right, innerWidth) - Math.max(q.left, 0), h = Math.min(q.bottom, innerHeight) - Math.max(q.top, 0); if (w > 0 && h > 0) cover = Math.max(cover, (w * h) / (innerWidth * innerHeight));
  }
  return { type: document.contentType, title: document.title, words: (document.body ? document.body.innerText : "").replace(/\s+/g, " ").trim().slice(0, 50000), rating: [...document.querySelectorAll('meta[name="rating" i]')].map((m) => m.content).join(" "), cover: Math.round(cover * 100) / 100 };
};

// ---- arriving on the page; replaces loading a local file in script 27
class Stop extends Error {}                                                     // the record is complete, nothing went wrong
const JOBS = new Map();
const addresses = (domain) => (RULES.proxy ? [`http://${domain}/`, `http://www.${domain}/`] : [`https://${domain}/`, `http://www.${domain}/`]);
// Open one address. An error answer without a body makes the browser fail although the server has answered; that is an answer too.
async function request(page, url, seconds) {
  let last = null; page.on("response", (r) => { if (r.request().isNavigationRequest() && r.frame() === page.mainFrame()) last = r; });
  try { await page.goto(url, { waitUntil: "domcontentloaded", timeout: seconds * 1000 }); return { answer: last, last: () => last }; }
  catch (x) { if (/download is starting/i.test(x.message)) return { download: true }; await page.waitForTimeout(300); return /RESPONSE_CODE_FAILURE/.test(x.message) && last ? { answer: last, last: () => last } : {}; }   // the wait lets the error page of the browser appear, which would interrupt the next address
}
async function arrive(page, id, res, CENSUS, settle) {
  const job = JOBS.get(id), end = (reason) => { res.reason = reason; throw new Stop(reason); }; let answer = null;
  while (!answer) {
    if (!job.urls.length || !job.visits) end("no answer");
    const url = job.urls[0], side = await page.context().newPage(), robots = await request(side, url + "robots.txt", 15); const rules = robots.answer && robots.answer.ok() ? await robots.answer.text().catch(() => null) : ""; await side.close().catch(() => {});
    if (robots.download || rules === null || (robots.answer && robots.answer.status() >= 500)) end("robots.txt cannot be read"); if (!robots.answer) { job.urls.shift(); continue; }
    if (!allowsHome(rules.slice(0, 500000))) end("excluded by robots.txt");
    job.visits--; res.visits = (res.visits || 0) + 1; const t = Date.now(), home = await request(page, url, RULES.load); if (home.download) end("no HTML page"); if (!home.answer) { job.urls.shift(); continue; }
    page.context().on("page", (p) => p !== page && p.close().catch(() => {}));   // no second window
    await page.waitForLoadState("load", { timeout: Math.max(1, RULES.load * 1000 - (Date.now() - t)) }).catch(() => { res.slow = true; }); await page.waitForTimeout(settle); answer = home.last();
  }
  res.status = answer.status(); if (res.status >= 400) end(reasonAgainst({ status: res.status })); const source = await answer.text().catch(() => null); res.host = new URL(page.url()).hostname; if (source !== null) res.source = hash(source);
  const look = async () => { const l = await page.evaluate(LOOK); return [l, /html/.test(l.type) ? await page.evaluate(CENSUS) : { text: 0, syn: {} }]; };
  const [l, census] = await look().catch(async () => { await page.waitForTimeout(2000); return look(); });                                           // a page may still be moving to its final address
  res.elements = census.text; res.text = hash(l.words.toLowerCase().replace(/\d+/g, "")); res.banner = l.cover;
  const reason = reasonAgainst({ ...l, status: res.status, host: res.host, elements: census.text }); if (reason) end(reason);
  const outside = Object.entries(census.syn).filter(([k]) => k.split("|").some((f) => f !== "rgb")).reduce((n, [, v]) => n + v, 0);
  res.usable = true; res.outside = outside / census.text; if (!job.full && res.outside < RULES.share) { res.light = true; throw new Stop("light"); }
}

// ---- script 27 with an open network
const once = (s, a, b) => { if (s.split(a).length !== 2) throw new Error("27_full_measure.cjs has changed: " + a.slice(0, 80)); return s.replace(a, () => b); };
let src = fs.readFileSync(path.join(__dirname, "27_full_measure.cjs"), "utf8").split("(async () => {\n  await loadAlfa()")[0];
src = once(src, 'colorScheme: "light", bypassCSP: true,', 'colorScheme: "light", acceptDownloads: false, bypassCSP: true,');
src = once(src, 'const html = fs.readFileSync(path.join(W, "dist", id + ".html"), "utf8"); await ctx.addInitScript(A.INIT);', "await ctx.addInitScript(ELEMENT_NUMBERS);");
src = once(src, 'await ctx.route("**/*", (r) => r.request().url() === "http://site.test/" ? r.fulfill({ contentType: "text/html; charset=utf-8", body: html }) : r.request().resourceType() === "image" ? r.fulfill({ contentType: "image/png", body: A.PNG }) : r.abort());', "");
src = once(src, 'await page.clock.setFixedTime(new Date(A.FIXED_TIME)); await page.goto("http://site.test/", { waitUntil: "load", timeout: 30000 }); await page.waitForTimeout(A.SETTLE);', "await arrive(page, id, res, A.CENSUS, A.SETTLE);");
src = once(src, ' mark("engines");', ' await page.waitForTimeout(150); res.again = thin(await A.audits(page, A.ORDERS[h]), true); res.sheets = await page.evaluate(SHEETS); mark("engines");');   // the unchanged page once more, so that changes of the page itself can be told apart
src = once(src, 'await extra("alfa_cut", () => page.evaluate(STRIP, KNOWN)); await extra("alfa_fixed", () => runAlfa(page)); mark("alfa without unknown rules");', "");   // needs style sheets that can be edited
const SHEETS = () => { let closed = 0; for (const s of document.styleSheets) try { void s.cssRules; } catch { closed++; } return { all: document.styleSheets.length, closed }; };   // closed: from another host, so Alfa cannot read them
const INIT_27 = fs.readFileSync(path.join(__dirname, "03_audit.cjs"), "utf8").match(/const INIT = `([\s\S]*?)`;/)[1], ELEMENT_NUMBERS = once(INIT_27, "let s=1;Math.random=()=>{s=(s*16807)%2147483647;return s/2147483647};", "");   // random numbers of the page stay as they are
const { site, loadAlfa, say, A } = new Function("require", "process", "__dirname", "arrive", "SHEETS", "ELEMENT_NUMBERS", src + "\nreturn { site, loadAlfa, say, A };")(require, { argv: ["", "", N, N2, path.dirname(OUT), OUT], stdout: process.stdout }, __dirname, arrive, SHEETS, ELEMENT_NUMBERS);

async function open() {   // sandbox on; names that point into this computer or its network are not resolved
  const inside = ["localhost", "*.localhost", "127.*", "10.*", "192.168.*", "169.254.*", "[::1]"].map((h) => `MAP ${h} ~NOTFOUND`).join(",");
  const b = await A.chromium.launch({ channel: "chrome", chromiumSandbox: true, ...(RULES.proxy ? { proxy: { server: RULES.proxy } } : { args: [`--host-resolver-rules=${inside}`] }) });
  const { processInfo } = await (await b.newBrowserCDPSession()).send("SystemInfo.getProcessInfo"); return [b, await b.newPage(), processInfo.find((p) => p.type === "browser").id];
}
async function main() {
  await loadAlfa(); let [b, helper, pid] = await open(), n = 0;
  const shut = async () => { try { process.kill(pid); } catch {} await Promise.race([b.close().catch(() => {}), new Promise((f) => setTimeout(f, 5000))]); }, renew = async () => { await shut(); [b, helper, pid] = await open(); };   // a normal close took 22 to 90 seconds here
  say({ t: "ready" });
  for await (const line of readline.createInterface({ input: process.stdin })) {
    if (!line.trim()) continue; const job = JSON.parse(line), id = "p" + String(job.place).padStart(5, "0"); JOBS.set(id, { full: job.full, urls: addresses(job.domain), visits: 2 }); if (++n % RULES.browser === 0) await renew();
    let r, visits = 0;
    do {
      say({ t: "start", site: id }); r = await A.limit(site(b, helper, id), PAGE_LIMIT, "page").catch((x) => ({ site: id, items: [], err: x.message })); visits += r.visits || 0;
      if (r.reason || r.light) delete r.err; else if (!r.err && r.items.some((i) => i.why === "error")) r.err = "an element could not be measured"; if (!r.err) break; await renew();
    } while (JOBS.get(id).visits > 0 && JOBS.get(id).urls.length);
    if (r.err) { r.reason = "loaded, but not measured"; r.items = []; } JOBS.delete(id); delete r.site;
    fs.appendFileSync(OUT, JSON.stringify({ place: job.place, chrome: b.version(), at: new Date().toISOString(), ...r, visits }) + "\n"); say({ t: "done", site: id, reason: r.reason, light: r.light, err: r.err });
  }
  await shut(); process.exit(0);
}
if (process.argv[6] === "check") {   // rules of this file that need no browser
  const eq = (a, b, what) => { if (a !== b) throw new Error(`${what}: ${a}, expected ${b}`); }, R = (t) => allowsHome(t), base = { status: 200, host: "a.org", type: "text/html", title: "News", words: "", rating: "", elements: 100 }, J = (o) => reasonAgainst({ ...base, ...o });
  for (const [t, want] of [["", true], ["User-agent: *\nDisallow: /", false], ["User-agent: *\nDisallow:", true], ["User-agent: *\nDisallow: /admin", true], ["User-agent: bot\nDisallow: /", true], ["User-agent: bot\nUser-agent: *\nDisallow: /", false], ["User-agent: *\nDisallow: /\nAllow: /$", true], ["User-agent: *\nDisallow: /\nAllow: /", true], ["User-agent: *\nDisallow: /*?", true], ["User-agent: *\nDisallow: *", false], ["User-agent: *\nCrawl-delay: 5\nDisallow: / # all", false], ["User-agent: a\nDisallow: /\nUser-agent: *\nAllow: /", true], ["<html>not found</html>", true]]) eq(R(t), want, JSON.stringify(t));
  for (const [o, want] of [[{}, null], [{ status: 403 }, "refuses automated visits"], [{ status: 404 }, "answers with an error"], [{ type: "application/pdf" }, "no HTML page"], [{ title: "Just a moment..." }, "refuses automated visits"], [{ words: "please solve the captcha", elements: 25 }, "refuses automated visits"], [{ words: "how a captcha works", elements: 300 }, null], [{ rating: "RTA-5042-1996-1400-1577-RTA" }, "adult site"], [{ host: "hugedomains.com" }, "parked or empty domain"], [{ title: "a.org domain is for sale" }, "parked or empty domain"], [{ elements: 19 }, "too little text"], [{ elements: 20 }, null], [{ host: "essex.ac.uk", title: "University of Essex" }, null]]) eq(J(o), want, JSON.stringify(o));
  console.log("rules ok");
} else main().catch((x) => { console.error(x); process.exit(1); });
