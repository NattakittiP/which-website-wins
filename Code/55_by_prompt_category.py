"""Do the main results hold in every category of prompts and for every model? Exploratory, 2027-01-01. Reads results, measures nothing.
Usage: python 55_by_prompt_category.py <results dir>"""
import sys, json, gzip, pathlib, numpy as np, pandas as pd
R = pathlib.Path(sys.argv[1]); B, SEED = 2000, 20270616; FIVE = {"axe-core": 0, "IBM": 2, "HTML_CodeSniffer": 4, "Alfa": 6, "QualWeb": 8}   # places of the as-shipped letters in "said"
def boot(d, num, den):                                       # ratio of sums with a 95% interval from resampled prompts
    c, u = pd.factorize(d.prompt); w = np.random.default_rng(SEED).multinomial(len(u), np.full(len(u), 1 / len(u)), size=B)[:, c]; num, den = np.asarray(num, float), np.asarray(den, float); return (num.sum() / den.sum(), *np.percentile((w @ num) / (w @ den), [2.5, 97.5]))
out = []
for SET, f, total in (("main", "sample.csv", 816), ("holdout", "holdout_sample.csv", 1943)):
    n = {}
    for l in gzip.open(R / f"raw/full_{SET}_records.jsonl.gz", "rt", encoding="utf8"):
        r = json.loads(l)
        if r.get("err") or any("rows" not in r[k][e] for k in ("load", "scroll", "rgb") for e in ("axe", "ibm", "hcs")) or r["census"]["text"] == 0: continue
        n[r["site"]] = {e: len({(x[0], x[2]) for x in r["load"][e]["rows"] if x[1] == "F"}) for e in ("axe", "ibm", "hcs")}
    N = pd.DataFrame(n).T; e = pd.read_csv(R / f"full_{SET}_elements.csv.gz", usecols=["site", "said", "below"]); e = e[e.below.astype(bool)]; L = pd.DataFrame({k: e.said.str[i].eq("F") for k, i in FIVE.items()}).assign(low=1).groupby(e.site).sum()
    D = pd.read_csv(R / f); D = D[(D.id + "_a").isin(N.index) & (D.id + "_b").isin(N.index)].reset_index(drop=True); assert len(D) == total
    s = pd.DataFrame({k: np.sign(N[k].reindex(D.id + "_b").values - N[k].reindex(D.id + "_a").values) for k in N}); D["ibm"], D["hcs"] = s.axe * s.ibm == -1, s.axe * s.hcs == -1
    for k in L: D[k] = L[k].reindex(D.id + "_a", fill_value=0).values + L[k].reindex(D.id + "_b", fill_value=0).values
    if SET == "holdout": ref = pd.read_csv(R / "full_holdout_reversals.csv"); ref = ref[ref.battles == "new prompts"].set_index("contrast").reversed; q = D[~D.prompt_in_main]; assert (q.ibm.sum(), q.hcs.sum()) == (ref["engine: axe-core to IBM"], ref["engine: axe-core to HTML_CodeSniffer"])
    eng = pd.read_csv(R / f"full_{SET}_engines.csv"); assert D["QualWeb"].sum() == eng[(eng.rule == "qualweb, as shipped") & (eng.says == "fails")].below.iloc[0]
    groups = [("all", "all", D)] + [("category", c, g) for c, g in D.groupby("category")] + [("model", m, g) for m in sorted(set(D.model_a) | set(D.model_b)) if len(g := D[(D.model_a == m) | (D.model_b == m)]) >= 30]
    for kind, name, g in groups:
        row = dict(sample="main" if SET == "main" else "new websites", group=kind, name=name, battles=len(g), prompts=g.prompt.nunique())
        for k in ("ibm", "hcs"): row[f"reversed_{k}"] = int(g[k].sum()); row[f"rate_{k}"], row[f"lo_{k}"], row[f"hi_{k}"] = boot(g, g[k], np.ones(len(g)))
        row["low_contrast"] = int(g.low.sum())
        if kind != "model":                                  # a battle holds two models, so found text is not split by model
            for k in FIVE: row[f"found_{k}"] = g[k].sum() / g.low.sum()
            best = max(FIVE, key=lambda k: g[k].sum()); row["best"] = best; row["best_found"], row["best_lo"], row["best_hi"] = boot(g, g[best], g.low)
        out.append(row)
T = pd.DataFrame(out); T.to_csv(R / "by_prompt_category.csv", index=False); pd.set_option("display.width", 260, "display.max_columns", 40)
print(T[T.group != "model"].drop(columns="group").round(3).to_string())
for k, g in T[T.group == "model"].groupby("sample"): print(k, len(g), "models;", g[["rate_ibm", "rate_hcs"]].describe().loc[["min", "50%", "max"]].round(3).to_string(), "| lower limit above 0:", (g.lo_ibm > 0).sum(), (g.lo_hcs > 0).sum())
