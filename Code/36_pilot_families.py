"""Main reversals without battles whose prompt family occurs in the pilot (exploratory). Usage: python 36_pilot_families.py <Results dir>"""
import sys, pathlib, numpy as np, pandas as pd
R = pathlib.Path(sys.argv[1]); F, C = pd.read_csv(R / "prompt_families.csv"), pd.read_csv(R / "site_counts.csv").set_index("site")
m = F[(F["sample"] == "main") & (F.id + "_a").isin(C.index)]; seen = m.family.isin(F[F["sample"] == "pilot"].family).values
d = lambda c: np.sign(C.loc[m.id + "_b", c].values - C.loc[m.id + "_a", c].values); out = []
for e in ("ibm", "hcs"):
    x = d("ref_axe") * d("ref_" + e) == -1
    for lab, k in (("all", seen | ~seen), ("no pilot family", ~seen)): out.append(dict(engine=e, battles=lab, n=int(k.sum()), reversed=int(x[k].sum()), rate=x[k].mean()))
assert [o["reversed"] for o in out if o["battles"] == "all"] == [180, 150]      # the main result must come back
T = pd.DataFrame(out); T.to_csv(R / "robust_pilot_families.csv", index=False); print(T.round(4).to_string())
