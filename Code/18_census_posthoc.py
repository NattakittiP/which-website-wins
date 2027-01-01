"""Exploratory questions asked after the census results were seen. Usage: python 18_census_posthoc.py <results dir> <census prefix>
1 Which engine do the pixels side with when two engines prefer opposite websites?  2 What did the engines say about low-contrast text that none of them fails?  3 Why are census counts lower than main-run counts?"""
import sys, json, glob, pathlib, itertools, numpy as np, pandas as pd
R = pathlib.Path(sys.argv[1]); ENG = ("axe", "ibm", "hcs"); B, SEED = 2000, 20270616; I = pd.read_csv(R / "census_elements.csv", low_memory=False); F = I[I.flagged]
C = {r["site"]: r for f in glob.glob(sys.argv[2] + "_[0-9]*.jsonl") for l in open(f, encoding="utf8") for r in [json.loads(l)]}; D = pd.read_csv(R / "sample.csv"); ok = {s for s in C if not C[s].get("err")}; D = D[(D.id + "_a").isin(ok) & (D.id + "_b").isin(ok)].reset_index(drop=True)
up = {p: k for k, p in enumerate(sorted(set(D.prompt)))}; W = np.random.default_rng(SEED).multinomial(len(up), np.full(len(up), 1 / len(up)), size=B)
def dec(m): c = F[m].groupby("site").size(); return np.sign((D.id + "_b").map(c).fillna(0).values - (D.id + "_a").map(c).fillna(0).values)
y, o = dec(F.below), []
for a, lab in (("s", "as shipped"), ("r", "as rgb")):
    for e, f in itertools.combinations(ENG, 2):
        p, q = dec(F[f"{e}_{a}"]), dec(F[f"{f}_{a}"]); rev = p * q == -1; first, second = rev & (y == p), rev & (y == q); w = W[:, D.prompt.map(up)]; n, d = w @ first, w @ (first | second); v = (n / np.where(d, d, np.nan)); lo, hi = np.nanpercentile(v, [2.5, 97.5])
        o.append(dict(colours=lab, first=e, second=f, battles=len(D), opposite=int(rev.sum()), pixels_with_first=int(first.sum()), pixels_with_second=int(second.sum()), pixels_tie=int((rev & (y == 0)).sum()), share_first=first.sum() / (first | second).sum(), lo=lo, hi=hi))
pd.DataFrame(o).to_csv(R / "census_posthoc_pairs.csv", index=False)
O = I[(I["mode"] == "all") & ~I.flagged].copy(); O["w"] = O.site.map(lambda s: C[s]["others"]) / O.site.map(O.site.value_counts()); O = O[O.below]; g = []
for k, m in {"axe-core needs review": O.s.str[0] == "U", "IBM needs review": O.s.str[1] == "U", "axe-core pass": O.s.str[0] == "P", "IBM pass": O.s.str[1] == "P", "no contrast result from any engine": O.s == "---", "background image or gradient": O.bgImage.astype(str) == "True"}.items(): g.append(dict(as_shipped=k, elements=int(m.sum()), of=len(O), weighted_share=O.w[m].sum() / O.w.sum()))
pd.DataFrame(g).to_csv(R / "census_posthoc_unreported.csv", index=False)
M, z = pd.read_csv(R / "contrast_by_site.csv"), []; ids = set(D.id)
for (a, col), (k, e) in itertools.product((("scroll", "s"), ("rgb", "r")), enumerate(ENG)):
    m = M[M.arm == a].set_index("site")[e]; keep = m.index.str[:-2].isin(ids); c = sum(C[s]["fails"][a][k] for s in m.index[keep]); i = int(F[f"{e}_{a[0]}"].sum()); z.append(dict(arm=a, engine=e, main=int(m.sum()), battles_not_measured=int(m[~keep].sum()), new_load=int(m[keep].sum() - c), not_located=c - i, census=i))
    assert z[-1]["main"] - z[-1]["battles_not_measured"] - z[-1]["new_load"] - z[-1]["not_located"] == i
pd.DataFrame(z).to_csv(R / "census_posthoc_counts.csv", index=False)
b = pd.read_csv(R / "census_battles.csv").query("analysis=='main'").set_index(["colours", "rule"]); assert len(D) == b.n.iloc[0]   # same battles and same decisions as the main analysis
for a, lab in (("s", "as shipped"), ("r", "as rgb")): assert all((dec(F[f"{e}_{a}"]) * y == -1).sum() == b.opposite[lab, e] for e in ENG)
for f in ("pairs", "unreported", "counts"): print(pd.read_csv(R / f"census_posthoc_{f}.csv").round(4).to_string())
