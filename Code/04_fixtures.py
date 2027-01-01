"""Known-answer check of the three engines. Usage: python 04_fixtures.py make <workdir> ; node 03_audit.cjs <nm> <workdir> 0 1 ; python 04_fixtures.py check <workdir>"""
import sys, json, pathlib
from rules import shared
W = pathlib.Path(sys.argv[2])
COL = {"hex": ("#d1d5db", "#ffffff"), "oklch": ("oklch(87.2% .01 258.338)", "oklch(100% 0 0)"), "clean": ("#111111", "#ffffff")}
FAULT = '<img src="x.png" width="40" height="40"><input type="text"><button type="button"></button><a href="/x"></a>'
OK = '<img src="x.png" alt="A cat" width="40" height="40"><label>Name <input type="text"></label><button type="button">Send</button><a href="/x">Read more</a>'
if sys.argv[1] == "make":
    (W / "dist").mkdir(parents=True, exist_ok=True)
    for k, (fg, bg) in COL.items():
        (W / "dist" / f"{k}.html").write_text(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Fixture</title></head><body style="background-color:{bg}"><main><h1 style="color:#000">Head</h1><p style="color:{fg};background-color:{bg}">Sample paragraph text for contrast</p>{OK if k == "clean" else FAULT}</main></body></html>', encoding="utf8")
else:
    R = {(r["site"], r["view"], r["rep"]): r for f in W.glob("audit_*.jsonl") for r in map(json.loads, open(f, encoding="utf8"))}
    four, bad = {"alt", "label", "button", "link"}, 0
    for k in COL:
        for v in "dm":
            r = R[(k, v, 0)]
            for e in ("axe", "ibm", "hcs"):
                got = {c for c, _ in shared(e, r["load"][e]["rows"])}; rgb = {c for c, _ in shared(e, r["rgb"][e]["rows"])}
                want = set() if k == "clean" else four | ({"contrast"} if k == "hex" or e == "axe" else set())
                want_rgb = set() if k == "clean" else {"contrast"}
                ok = got == want and rgb == want_rgb; bad += not ok
                print("PASS" if ok else "FAIL", k, v, e, sorted(got), "| rgb arm", sorted(rgb))
    sys.exit(bool(bad))
