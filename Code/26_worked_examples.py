"""Real battles used as worked examples in the documents. Usage: python 26_worked_examples.py <results dir>. Writes worked_examples.json.
Rule: the first battle by id that IBM reverses against axe-core at the reference load, that IBM decides against the pixel reference as shipped, and with it as rgb."""
import sys, json, pathlib, numpy as np, pandas as pd
R = pathlib.Path(sys.argv[1]); C = pd.read_csv(R / "site_counts.csv").set_index("site"); S = pd.read_csv(R / "sample.csv").sort_values("id"); E = pd.read_csv(R / "census_elements.csv", low_memory=False); E = E[E.flagged]; bad = {s[:-2] for s in json.load(open(R / "census_flow.json"))["site_errors"]}
n = lambda m: E[m].groupby("site").size().to_dict(); K = dict(below=n(E.below), **{f"{e}_{a}": n(E[f"{e}_{a}"]) for e in ("axe", "ibm", "hcs") for a in "sr"}); sg = lambda a, b: int(np.sign(b - a)); found = []
for i in S.id:
    a, b = i + "_a", i + "_b"
    if a not in C.index or b not in C.index or i in bad: continue
    d = {k: sg(v.get(a, 0), v.get(b, 0)) for k, v in K.items()}
    if sg(C.ref_axe[a], C.ref_axe[b]) * sg(C.ref_ibm[a], C.ref_ibm[b]) == -1 and d["ibm_s"] * d["below"] == -1 and d["ibm_r"] == d["below"] != 0: found.append(i)
i = found[0]; r = S[S.id == i].iloc[0]; o = dict(battles_meeting_rule=len(found), battle=i, category=r.category, model_a=r.model_a, model_b=r.model_b)
for s in "ab":
    k = f"{i}_{s}"; o[s] = {**{c: int(C.loc[k, c]) for c in ("ref_axe", "ref_ibm", "ref_hcs", "ref_elements", "ref_text")}, "density_axe": 100 * C.ref_axe[k] / C.ref_elements[k], **{q: int(v.get(k, 0)) for q, v in K.items()}}
x = E[E.below & E.s.eq("F--") & E.r.str[1].eq("F")]; x = x[x.site.str.startswith(i)].sort_values(["site", "uid"]).iloc[0]; o["element"] = dict(site=x.site, uid=int(x.uid), tag=x.tag, px=x.px, bold=bool(x.bold), threshold=x.thr, text_rgb=x.fg, background_rgb=x.bg, ratio=float(x.ratio), as_shipped=x.s, as_rgb=x.r)
json.dump(o, open(R / "worked_examples.json", "w"), indent=1); print(json.dumps(o, indent=1))
