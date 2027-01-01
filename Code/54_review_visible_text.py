"""Choices against the pixels when "needs review" counts as a failure, with the engines' reports on measured-list text only.
Exploratory, 2027-01-01. Reads results, measures nothing. Usage: python 54_review_visible_text.py <results dir>"""
import sys, pathlib, numpy as np, pandas as pd
R = pathlib.Path(sys.argv[1]); d = pd.read_csv(R / "full_holdout_elements.csv.gz", usecols=["site", "said", "below"]); h = pd.read_csv(R / "holdout_sample.csv", usecols=["id", "prompt_in_main"]).set_index("id").prompt_in_main
ARMS = ["axe-core, as shipped", "axe-core, as rgb", "IBM, as shipped", "IBM, as rgb", "HTML_CodeSniffer, as shipped", "HTML_CodeSniffer, as rgb"]   # order of the letters in "said"
b = pd.DataFrame({"site": d.site, "pixels": d.below.astype(bool)})
for i, a in enumerate(ARMS): c = d.said.str[i]; b[a] = c.eq("F"); b[a + ", with review"] = c.isin(["F", "U"])
g = b.groupby("site").sum(); g["id"], side = g.index.str[:-2], g.index.str[-1]; A, B = (g[side == s].set_index("id") for s in "ab")
ids = [i for i in A.index.union(B.index) if not h[i]]; D = np.sign(A.reindex(ids, fill_value=0) - B.reindex(ids, fill_value=0)); y = D.pixels   # a website without listed text counts 0
out = pd.DataFrame([dict(rule=k, n=len(ids), same=int((D[k] == y).sum()), opposite=int((D[k] * y == -1).sum())) for k in D if k != "pixels"])
assert len(ids) == 1766 and (out.same + out.opposite <= out.n).all()
ref = pd.read_csv(R / "full_holdout_battles.csv"); ref = ref[(ref.battles == "new prompts") & (ref.reference == "pixels, all text")].set_index("rule").opposite
short = {"axe-core": "axe", "IBM": "ibm", "HTML_CodeSniffer": "hcs"}; out["opposite_all_reports"] = [int(ref[short[r.split(",")[0]] + r[r.index(","):]]) for r in out.rule]
out.to_csv(R / "review_visible_text.csv", index=False); print(out.to_string())
