"""Known-answer check of the pixel measurement. Usage: python 12_pixel_fixtures.py make <workdir> ; node 11_pixel_contrast.cjs <nm> <workdir> 0 1 <workdir>/sample.csv <workdir>/out ; python 12_pixel_fixtures.py check <workdir>"""
import sys, json, pathlib
W = pathlib.Path(sys.argv[2]); T = "Sample text for contrast"
def lum(c): return sum(k * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for k, v in zip((.2126, .7152, .0722), (x / 255 for x in c)))
def cr(a, b): a, b = sorted((lum(a), lum(b))); return (b + .05) / (a + .05)
WHITE, g = (255,) * 3, lambda v: (v,) * 3
CASES = {  # name: (html, expected ratio or reason, tolerance; .06 allows 127.5 to round either way)
    "pass454": (f'<p id="pass454" style="color:#767676">{T}</p>', cr(g(118), WHITE), .01), "fail448": (f'<p id="fail448" style="color:#777">{T}</p>', cr(g(119), WHITE), .01),
    "small": (f'<p id="small" style="color:#767676;font-size:10px;font-weight:300">{T}</p>', cr(g(118), WHITE), .01),
    "oklch": (f'<p id="oklch" style="color:oklch(87.2% .01 258.338);background:oklch(100% 0 0)">{T}</p>', cr((209, 213, 220), WHITE), .02),
    "opacity": (f'<div style="opacity:.5"><p id="opacity" style="color:#000">{T}</p></div>', cr(g(128), WHITE), .06), "alpha": (f'<p id="alpha" style="color:rgb(0 0 0 / .5)">{T}</p>', cr(g(128), WHITE), .06),
    "layers": (f'<div style="background:#000"><div style="background:rgb(255 255 255 / .5)"><p id="layers" style="color:#fff">{T}</p></div></div>', cr(WHITE, g(128)), .04),
    "image": (f'<div style="background:url(x.png)"><p id="image" style="color:#fff">{T}</p></div>', cr(WHITE, g(128)), .01), "cliptext": (f'<p id="cliptext" style="background:linear-gradient(#777,#777);-webkit-background-clip:text;color:transparent">{T}</p>', cr(g(119), WHITE), .01),
    "child": (f'<p id="child" style="color:#777">{T} <b style="color:#000">other text</b></p>', cr(g(119), WHITE), .01), "placeholder": ('<input id="placeholder" class="ph" placeholder="Sample text">', cr(g(119), WHITE), .01),
    "below": (f'<div style="height:3000px"></div><p id="below" style="color:#777">{T}</p>', cr(g(119), WHITE), .01),
    "cover": (f'<div style="position:relative"><p id="cover" style="color:#777">{T}</p><div style="position:absolute;inset:0;background:#fff"></div></div>', "no visible glyph pixel", 0), "zero": (f'<p id="zero" style="opacity:0">{T}</p>', "no visible glyph pixel", 0),
    "wrapper": (f'<div id="wrapper"><p>{T}</p></div>', "no text of its own", 0)}
if sys.argv[1] == "make":
    (W / "dist").mkdir(parents=True, exist_ok=True); (W / "dist" / "f.html").write_text('<!doctype html><html lang="en"><meta charset="utf-8"><title>F</title><style>*{transition:all .3s}.ph::placeholder{color:#777;opacity:1}</style><body style="background:#fff">' + "".join(v[0] for v in CASES.values()) + "</body></html>", encoding="utf8")
    (W / "sample.csv").write_text("site,arm,stratum,uid\n" + "".join(f"f,scroll,x,#{k}\n" for k in CASES))
else:
    got = {i["uid"][1:]: i for i in json.loads(open(W / "out_0.jsonl").readline())["items"]}; bad = 0
    for k, (_, want, tol) in CASES.items():
        i = got[k]; ok = i.get("why") == want if isinstance(want, str) else abs(i.get("ratio", 0) - want) <= tol; bad += not ok; print("PASS" if ok else "FAIL", k, "expected", want if isinstance(want, str) else f"{want:.4f}", "got", i.get("why") or f"{i['ratio']:.4f}")
    sys.exit(bool(bad))
