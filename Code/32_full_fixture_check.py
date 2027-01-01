"""Known-answer check of the group measurement, on the page of 12_pixel_fixtures.py. Usage: python 32_full_fixture_check.py <full.jsonl> (made by: python 12_pixel_fixtures.py make <workdir>; echo f | node 27_full_measure.cjs <nm> <nm2> <workdir> <workdir>/full.jsonl)"""
import sys, json, pathlib
src = (pathlib.Path(__file__).parent / "12_pixel_fixtures.py").read_text(encoding="utf8").split("if sys.argv[1] ==")[0]; exec(src.replace("sys.argv[2]", "'.'"), globals())
it = json.loads(open(sys.argv[1], encoding="utf8").readline())["items"]; want = []            # items come in document order; hidden text and form fields are not visible text of the page
for k, (_, w, tol) in CASES.items(): want += [] if k in ("zero", "placeholder") else [("wrapper > p", 21.0, .01)] if k == "wrapper" else [(k, w, tol)] + ([("child > b", 21.0, .01)] if k == "child" else [])
assert len(it) == len(want), (len(it), len(want)); bad = 0
for (k, w, tol), i in zip(want, it): g = i.get("why") or i["ratio"]; ok = g == w if isinstance(w, str) else not isinstance(g, str) and abs(g - w) <= tol; bad += not ok; print("PASS" if ok else "FAIL", k, "expected", w if isinstance(w, str) else f"{w:.4f}", "got", g if isinstance(g, str) else f"{g:.4f}", i["how"], "| style sheet calculation", i["css"])
sys.exit(bool(bad))
