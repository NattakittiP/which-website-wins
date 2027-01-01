"""Test of scripts 39 to 42 with made-up websites. No public page is visited: the browser talks to a proxy on this computer that answers for every name.
Usage: python 43_public_selftest.py <scratch folder> [--workers 1]"""
import argparse, contextlib, gzip, importlib.util, json, pathlib, os, shutil, sys, threading, time, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import public_rules as rules


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


RGB, OKLCH = "#aaa", "oklch(0.75 0 0)"   # both about 2.3 to 1 on white


def html(name, color=RGB, n=24, head="", tail="", title=None, dark=6):
    text = "".join(f'<p style="color:{color if k >= dark else "#111"}">Sentence {"abcdefghijklmnopqrstuvwxyz"[k]} of the page {name}</p>' for k in range(n))
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title or name}</title>{head}</head><body style="background:#fff">{text}{tail}</body></html>'


EVERYTHING = ('<link rel="stylesheet" href="http://cdn.test/x.css">',
              '<div class="cookie-banner" style="position:fixed;bottom:0;left:0;right:0;height:320px;background:#eee;color:#111">We use cookies</div><script>alert(1);window.open("http://pop.test/");setInterval(()=>{document.title+="."},50)</script>')
SHADOW = '<consent-box></consent-box><script>document.querySelector("consent-box").attachShadow({mode:"open"}).innerHTML="<div style=\'position:fixed;bottom:0;left:0;right:0;height:320px;background:#eee\'>We use cookies</div>"</script>'
SITES = [   # name, what the test expects, body or (status, type, body); None: the server hangs up
    ("plain.test", "part R", html("plain")),
    ("norobots.test", "excluded by robots.txt", html("norobots")),
    ("gone.test", "no answer", None),
    ("modern-in-r.test", "part R", html("modernr", OKLCH)),
    ("refused.test", "refuses automated visits", (403, "text/html", html("refused"))),
    ("onlywww.test", "part R", None),
    ("copy.test", "same site as an earlier page", html("plain")),
    ("plain.example", "same site as an earlier page", html("plain two")),
    ("modern1.test", "part M", html("modern one", OKLCH)),
    ("light.test", "usable, too few colours outside rgb()", html("light", tail=SHADOW)),
    ("challenge.test", "refuses automated visits", html("challenge", title="Just a moment...")),
    ("parked.test", "parked or empty domain", html("parked", title="parked.test domain is for sale")),
    ("few.test", "too little text", html("few", n=19)),
    ("file.test", "no HTML page", (200, "text/plain", "words " * 50)),
    ("grown-up.test", "adult site", html("grownup", head='<meta name="rating" content="adult">')),
    ("badrobots.test", "robots.txt cannot be read", html("badrobots")),
    ("slow.test", "part M", html("slow", OKLCH, tail='<img src="http://hang.test/x.png">')),
    ("broken.test", "answers with an error", (500, "text/html", html("broken"))),
    ("inside.test", "no answer", (302, "http://gone.test/", "")),
    ("mover.test", "part M", html("mover", tail='<script>setTimeout(()=>location.replace("http://target.test/"),100)</script>')),
    *[(f"later{k}.test", None, html(f"later {chr(97 + k)}", OKLCH)) for k in range(6)],
]
EXTRA = {"www.onlywww.test": html("onlywww"), "target.test": html("target", OKLCH, head=EVERYTHING[0], tail=EVERYTHING[1]), "pop.test": html("pop")}
ROBOTS = {"norobots.test": (200, "User-agent: *\nDisallow: /"), "badrobots.test": (503, "")}
seen = []


class Proxy(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def do_CONNECT(self):
        self.send_error(403)

    def do_GET(self):
        u = urlsplit(self.path)
        body = {**{s[0]: s[2] for s in SITES}, **EXTRA}.get(u.hostname)
        if u.hostname == "hang.test":
            time.sleep(20)
            return
        if u.hostname == "cdn.test":
            return self.answer(200, "text/css", ".x{color:red}")
        if body is None:
            if u.hostname in ("gone.test", "www.gone.test", "onlywww.test", "www.inside.test"):
                self.close_connection = True
                return
            return self.answer(404, "text/plain", "")
        if u.path == "/robots.txt":
            status, text = ROBOTS.get(u.hostname, (404, ""))
            return self.answer(status, "text/plain", text)
        if u.path != "/":
            return self.answer(404, "text/plain", "")
        seen.append(u.hostname)
        status, kind, text = body if isinstance(body, tuple) else (200, "text/html; charset=utf-8", body)
        self.answer(status, kind, text)

    def answer(self, status, kind, text):
        data = text.encode()
        self.send_response(status)
        self.send_header("Location" if status == 302 else "Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


def check(name, ok, detail=""):
    print(("ok      " if ok else "FAILED  ") + name, detail if not ok else "")
    return ok


def small_checks():
    d, k = rules.direction, rules.site_key
    good = check("direction needs both counts of the unchanged page", [d(0, 5, 0), d(5, 0, 5), d(0, 3, 5), d(2, 2, 2), d(0, 5, 5), d(3, 6, 4)] == [1, -1, 0, 0, 0, 1])
    good &= check("address to site", [k("www.a.co.uk", {"a.co.uk"}), k("shop.b.com", {"b.com", "c.com"}), k("www.x.io", set()), k("a.co.uk:80", {"co.uk", "a.co.uk"})] == ["a.co.uk", "b.com", "x.io", "a.co.uk"])
    rec = lambda i, outside=0.0, **o: dict(usable=True, host=f"s{i}x.org", text=str(i), outside=outside, **o)
    A = {p: rec(p, 0.5 if p % 2 else 0.0) for p in range(1, 400)}
    c = rules.choose(A, range(1, 400), set())
    good &= check("parts fill in order and do not overlap", c.random == list(range(1, 51)) and c.modern == list(range(51, 150, 2)) and c.waiting is None)
    B = {p: r for p, r in A.items() if p != 60}
    good &= check("a missing place stops the choice there", rules.choose(B, range(1, 400), set()).waiting == 60)
    A[3]["light"] = True
    good &= check("a light record cannot enter part R", rules.choose(A, range(1, 400), set()).waiting == 3)
    del A[3]["light"]
    A[200]["scroll"] = "changed"                                             # engine answers must not influence the choice
    for r in A.values():
        r["items"] = object()
    good &= check("the choice does not look at engines or pixels", rules.choose(A, range(1, 400), set()).modern == c.modern)
    return good


def order_checks(run, folder):
    f = folder / "tranco_TEST.zip"
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("top-1m.csv", "\r\n".join(f"{i},d{i}.com" for i in range(1, 102001)) + "\r\n")
    t = run.read_list(f)
    a, five = run.draw(t)
    b, _ = run.draw(t)
    good = check("order: repeatable, within the ranks, no place twice", a.equals(b) and len(a) == rules.CAP and a["rank"].max() <= rules.RANKS and a.domain.is_unique and a.place.tolist() == list(range(1, rules.CAP + 1)))
    return good & check("trial pages cannot be in the sample", five["rank"].min() > rules.RANKS and not set(five.domain) & set(a.domain))


def random_records(g, effect, n=260):
    """Records with everything that can go wrong: gone pages, copies, pages that move, engines without an answer, disabled text."""
    out, names = {}, {"axe": "color-contrast", "ibm": "text_contrast_sufficient", "hcs": "Principle1.Guideline1_4.1_4_3.G18.Fail"}
    for p in range(1, n + 1):
        if g.random() < .15:
            out[p] = dict(place=p, reason="no answer", items=[])
            continue
        site = p if g.random() < .95 else int(g.integers(1, p + 1))
        items = [dict(uid=u, thr=4.5, ratio=None if g.random() < .1 else float(g.uniform(1, 9)), disabled=bool(g.random() < .1)) for u in range(30)]

        def answer(engine, share):
            if g.random() < .04:
                return dict(err="timeout")
            return dict(rows=[[names[engine], "F", i["uid"], "P"] for i in items if (i["ratio"] or 9) < 4.5 and g.random() < share] + [[names[engine], "U", 5, "P"], [names[engine], "F", -1, ""], ["other", "F", 3, "P"]])

        arm = lambda share: {e: answer(e, 1 if e == "axe" else share) for e in names}
        out[p] = dict(place=p, usable=True, host=f"www.s{site}x.org", text=str(site), outside=float(g.choice([0, .05, .10, .6])), elements=30, banner=0.0, sheets=dict(all=1, closed=0), items=items, scroll=arm(.3), rgb=arm(.45 if effect else .3), again=arm(.3), alfa=dict(err="x"), qw=dict(rows=[["QW-ACT-R37", "F", 1]]))
    return out


def two_counts_agree(analyse, recount, folder):
    """Analysis and recount on random sets of 260 pages with the real limits of the plan: 6 with an effect of the colours, 14 without."""
    listed, f, good, supported = {f"s{i}x.org" for i in range(1, 261)}, folder / "random", True, {True: 0, False: 0}
    f.mkdir()
    with zipfile.ZipFile(f / "tranco.zip", "w") as z:
        z.writestr("top-1m.csv", "".join(f"{i},s{i}x.org\n" for i in range(1, 261)))
    order = pd.DataFrame(dict(place=range(1, 261), rank=range(1, 261), domain=[f"s{i}x.org" for i in range(1, 261)]))
    order.to_csv(f / "order.csv.gz", index=False)
    for seed in range(20):
        records = random_records(np.random.default_rng(seed), seed < 6)
        with gzip.open(f / "records.jsonl.gz", "wt", encoding="utf8") as h:
            h.writelines(json.dumps(r) + "\n" for r in records.values())
        analyse.rules.CAP, before = 260, analyse.rules.CAP
        _, _, T = analyse.analyse(records, order, listed, f)
        analyse.rules.CAP = before
        supported[seed < 6] += int(T.supported.sum())
        sys.argv = ["42", str(f / "records.jsonl.gz"), str(f / "order.csv.gz"), str(f / "tranco.zip"), str(f / "public_tests.csv")]
        try:
            with contextlib.redirect_stdout(open(os.devnull, "w")):
                recount.main()
        except SystemExit:
            good = False
    return check("analysis and recount agree on 20 random sets", good) & check(f"supported: {supported[True]} of 18 tests with an effect, {supported[False]} of 42 without", supported[True] >= 15 and supported[False] <= 4)


def hash_checks(run, folder):
    """The guard against scripts that change after the hashes were written, on a copy of the scripts."""
    top = folder / "hashes"
    (top / "Code").mkdir(parents=True)
    (top / "Results/raw").mkdir(parents=True)
    names = [f"Code/{x}" for x in run.FROZEN] + ["Results/raw/public_order.csv.gz"]
    for x in run.FROZEN:
        shutil.copy(HERE / x, top / "Code")
    (top / names[-1]).write_bytes(b"x")

    def refuses(listed):
        (top / "Results/public_freeze_hashes.txt").write_text("# fixed\n" + "".join(f"{h} *{x}\n" for x, h in listed.items()), encoding="utf8")
        try:
            run.check_hashes(top / "Results")
            return False
        except SystemExit:
            return True

    right = {x: run.sha(top / x) for x in names}
    good = check("hashes: accepted when all match", not refuses(right))
    good &= check("hashes: refused when one file is not listed", refuses({x: h for x, h in right.items() if x != names[0]}))
    (top / names[0]).write_text("PART = 5", encoding="utf8")
    return good & check("hashes: refused when a script has changed", refuses(right))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("scratch", type=pathlib.Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    a.scratch = a.scratch.resolve()
    out = a.scratch / "public_selftest"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    run, analyse, recount = load("40_public_run"), load("41_public_analyse"), load("42_public_recount")
    good = small_checks() & order_checks(run, out) & hash_checks(run, out) & two_counts_agree(analyse, recount, out)

    rules.PART = recount.PART = 3
    rules.MIN_PART = recount.MIN_PART = 1
    rules.LOAD_SECONDS, rules.BROWSER = 6, 4
    server = ThreadingHTTPServer(("127.0.0.1", 0), Proxy)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    order = pd.DataFrame(dict(place=range(1, len(SITES) + 1), rank=range(1, len(SITES) + 1), domain=[s[0] for s in SITES]))
    listed = set(order.domain)
    r = run.Run(a, order, listed, out, proxy=f"http://127.0.0.1:{server.server_port}")
    good &= check("the run ends by itself", r.go())
    c = rules.choose(r.records, order.place, listed)
    for place, (name, want, _) in enumerate(SITES, 1):
        got = "part R" if place in c.random else "part M" if place in c.modern else c.reasons.get(place)
        good &= check(f"{name}: {want}", got == want, f"got {got}, {r.records.get(place, {}).get('err')}")
    good &= check("no page after the last needed one, apart from those under way", max(r.records) < max(c.modern) + 2 * a.workers + 1, str(max(r.records)))
    good &= check("no home page was opened more than twice, excluded ones never", max(map(seen.count, seen)) <= 2 and not {"norobots.test", "badrobots.test"} & set(seen), str(seen))
    full = {p: r.records[p] for p in c.random + c.modern}
    good &= check("slow page is marked and measured", bool(r.records[17].get("slow")) and len(r.records[17]["items"]) == 24)
    m = r.records[20]
    good &= check("target page: address, banner, closed style sheet", (m["host"], m["banner"] > .3, m["sheets"]) == ("target.test", True, dict(all=1, closed=1)), str((m["host"], m["banner"], m["sheets"])))
    good &= check("a consent banner inside a shadow root is marked", r.records[10]["banner"] > .3, str(r.records[10]["banner"]))
    raw = json.dumps(full)
    good &= check("no words of a page in the records", "Sentence" not in raw and "We use" not in raw)

    again = run.Run(a, order, listed, out, proxy="")
    good &= check("a new start visits nothing again", again.next_job() is None)
    f = sorted(out.glob("w*.jsonl"))[0]
    f.write_bytes(f.read_bytes() + b'{"place": 9, "cut')
    good &= check("a cut line does no harm", len(run.Run(a, order, listed, out).records) == len(r.records) and f.read_bytes().endswith(b"\n"))

    source, order_file, list_file = out / "records.jsonl.gz", out / "order.csv.gz", out / "tranco_SMALL.zip"
    run.pack(r, source)
    order.to_csv(order_file, index=False)
    with zipfile.ZipFile(list_file, "w") as z:
        z.writestr("top-1m.csv", "".join(f"{i},{d}\n" for i, d in zip(order["rank"], order.domain)))
    records = {x["place"]: x for x in map(json.loads, gzip.open(source, "rt", encoding="utf8"))}
    flow, P, T = analyse.analyse(records, order, listed, out)
    print(P[["part", "elements", "outside", "measured", "below", "ibm, as shipped", "ibm, as rgb", "ibm, as shipped, again", "hcs, as shipped", "hcs, as rgb", "axe, as shipped", "axe, as rgb", "alfa, as shipped", "qualweb, as shipped"]].to_string())
    print(T.round(4).to_string())
    open_view = P[P.place != 20]
    good &= check("18 grey sentences of 24 are below the limit", (open_view.below == 18).all() and (open_view.measured == 24).all())
    hidden = [i for i in m["items"] if i.get("ratio") is None]
    good &= check("text that the banner covers at every scroll position is not measured, all other text is", 0 < len(hidden) < 12 and all("covered" in i["why"] or "glyph" in i["why"] for i in hidden) and all(i["ratio"] < 4.5 or i["ratio"] > 12 for i in m["items"] if i.get("ratio")), str([i.get("why") for i in hidden]))
    good &= check("IBM: silent on oklch(), complete on rgb()", (P[P.part == "M"]["ibm, as shipped"] == 0).all() and (P[P.part == "M"]["ibm, as rgb"] == 18).all() and P["ibm, as shipped"].iloc[0] == 18)
    good &= check("tests count three pages in one direction", T.more.tolist()[0] == 3 and T.more.tolist()[2] == 3 and T.fewer.sum() == 0)
    texts = "".join((out / x).read_text(encoding="utf8") for x in ("public_flow.csv", "public_pages.csv", "public_tests.csv", "public_shares.csv", "public_engines.csv"))
    good &= check("no address in the result files", ".test" not in texts and "target" not in texts)
    sys.argv = ["42", str(source), str(order_file), str(list_file), str(out / "public_tests.csv")]
    recount.main()
    (out / "bad.csv").write_text((out / "public_tests.csv").read_text().replace(",3,0,", ",2,1,", 1))
    sys.argv[4] = str(out / "bad.csv")
    try:
        with contextlib.redirect_stdout(open(os.devnull, "w")):
            recount.main()
        good = check("the recount notices a wrong number", False)
    except SystemExit:
        good &= check("the recount notices a wrong number", True)
    trial = out / "trial"
    trial.mkdir()
    five = run.Run(a, order[order.domain.isin(["light.test", "gone.test"])], listed, trial, proxy=r.proxy, everything=True)
    good &= check("trial: every page is measured in full, also one without modern colours", five.go() and len(five.records[10]["items"]) == 24 and five.records[3]["reason"] == "no answer")
    server.shutdown()
    print("ALL TESTS PASSED" if good else "SOME TESTS FAILED")
    sys.exit(not good)


if __name__ == "__main__":
    main()
