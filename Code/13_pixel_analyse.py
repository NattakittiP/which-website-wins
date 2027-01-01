"""Compare engine contrast failures with rendered-pixel contrast. Usage: python 13_pixel_analyse.py <pixel_*.jsonl prefix> <sample.csv> <outdir>"""
import sys, json, glob, pathlib, numpy as np, pandas as pd
from rules import MAP
PRE, SAMPLE, OUT = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3]); ENG = ("axe", "ibm", "hcs"); B, SEED = 2000, 20270616
M = {(r["site"], i["arm"], i["uid"]): i for f in glob.glob(PRE + "_*.jsonl") for r in map(json.loads, open(f, encoding="utf8")) for i in r["items"]}
D = pd.read_csv(SAMPLE, dtype={"uid": str})
def judge(r):
    i = M.get((r.site, r.arm, r.uid))
    if i is None or i.get("gone") or "again" not in i: return dict(verdict="not relocated", why="page or element missing")
    v = "".join("F" if any(MAP[e](x[0], x[3]) == "contrast" and x[1] == "F" for x in i["again"][e]) else "." for e in ENG)
    k = {q: i.get(q) for q in ("tag", "px", "bold", "thr", "opacity", "disabled", "ariaHidden", "clipText", "bgImage", "moving", "pictograph", "ratio", "p05", "p95", "max", "core", "visible", "fg", "bg", "why")}
    if i["tag"] != r.tag or v != ("..." if r.stratum == "PP-" else r.stratum): return {**k, "verdict": "not relocated", "why": "engine result differs in the new load"}
    if i.get("ratio") is None: return {**k, "verdict": "not measured"}
    return {**k, "verdict": "above" if i["ratio"] >= i["thr"] else "exempt" if i["disabled"] else "below"}
D = D.drop(columns="tag").join(pd.DataFrame([judge(r) for r in D.itertuples()])); D.to_csv(OUT / "pixel_elements.csv", index=False)
D["mixed"] = (D.p05 < D.thr) & (D.p95 >= D.thr); D["near"] = (D.ratio - D.thr).abs() < .1
L = D[D.verdict != "not relocated"]; sites = np.array(sorted(L.site.unique())); W = np.random.default_rng(SEED).multinomial(len(sites), np.full(len(sites), 1 / len(sites)), size=B).astype(float); W = np.vstack([np.ones(len(sites)), W]); pos = {s: k for k, s in enumerate(sites)}
def tot(d): w = np.zeros(B + 1); s = d.site.map(pos).to_numpy(); return W[:, s].sum(1) if len(s) else w
def ci(x): x0, b = x[0], x[1:]; b = b[np.isfinite(b)]; return (x0, *np.percentile(b, [2.5, 97.5]))
rows = []
for (arm, st), d in D.groupby(["arm", "stratum"]):
    l = d[d.verdict != "not relocated"]; m = l[l.verdict != "not measured"]
    with np.errstate(all="ignore"): p, lo, hi = ci(tot(m[m.verdict == "below"]) / tot(m))
    rows.append(dict(arm=arm, stratum=st, frame=int(d.N.iloc[0]), sampled=len(d), relocated=len(l), measured=len(m), below=int((m.verdict == "below").sum()), exempt=int((m.verdict == "exempt").sum()), above=int((m.verdict == "above").sum()), not_measured=len(l) - len(m), sites=m.site.nunique(), share_below=p, lo=lo, hi=hi, mixed=int(m.mixed.sum()), near=int(m.near.sum()), moving=int(m.moving.sum()), median_ratio=m.ratio.median()))
pd.DataFrame(rows).to_csv(OUT / "pixel_strata.csv", index=False)
# Weighted to the frame: each stratum counts with its number of elements N. Shares use relocated elements as the base of a stratum.
SP = ["F..", ".F.", "..F", "FF.", "F.F", ".FF", "FFF"]
def weighted(L, arm, drop=None):
    X = L[L.arm == arm]; X = X if drop is None else X[~drop(X)]; g = {s: X[X.stratum == s] for s in SP}; N = {s: float(d.N.iloc[0]) if len(d) else 0. for s, d in g.items()}
    with np.errstate(all="ignore"): return {v: {s: N[s] * np.nan_to_num(tot(d[d.verdict == v]) / tot(d)) if len(d) else np.zeros(B + 1) for s, d in g.items()} for v in ("below", "above", "exempt", "not measured")}
def tables(L, name, drop=None):
    E, Q = [], []
    for arm in ("scroll", "rgb"):
        Z = weighted(L, arm, drop); sm = lambda v, ss: sum((Z[v][s] for s in ss), np.zeros(B + 1)); allb = sm("below", SP)
        for k, e in enumerate(ENG):
            ss = [s for s in SP if s[k] == "F"]; b, a, x, n = (sm(v, ss) for v in ("below", "above", "exempt", "not measured"))
            E.append(dict(analysis=name, arm=arm, engine=e, **dict(zip(("confirmed", "confirmed_lo", "confirmed_hi"), ci(b / (b + a + x)))), **dict(zip(("confirmed_of_all", "all_lo", "all_hi"), ci(b / (b + a + x + n)))), **dict(zip(("found", "found_lo", "found_hi"), ci(b / allb))), missed=allb[0] - b[0], below_est=b[0]))
        for i, j in ((0, 1), (0, 2), (1, 2)):
            only_i, only_j = [s for s in SP if s[i] == "F" and s[j] != "F"], [s for s in SP if s[j] == "F" and s[i] != "F"]; ok_i = sm("below", only_i) + sm("above", only_j) + sm("exempt", only_j); ok_j = sm("below", only_j) + sm("above", only_i) + sm("exempt", only_i)
            Q.append(dict(analysis=name, arm=arm, first=ENG[i], second=ENG[j], disagree=int(sum(L[(L.arm == arm) & (L.stratum == s)].N.iloc[0] for s in only_i + only_j if len(L[(L.arm == arm) & (L.stratum == s)]))), **dict(zip(("sides_first", "lo", "hi"), ci(ok_i / (ok_i + ok_j)))),
                **dict(zip(("first_only_below", "fo_lo", "fo_hi"), ci(sm("below", only_i) / (sm("below", only_i) + sm("above", only_i) + sm("exempt", only_i))))), **dict(zip(("second_only_below", "so_lo", "so_hi"), ci(sm("below", only_j) / (sm("below", only_j) + sm("above", only_j) + sm("exempt", only_j)))))))
    return E, Q
E, Q = [], []
for name, drop in (("main", None), ("without mixed or near-threshold", lambda x: x.mixed | x.near), ("without moving", lambda x: x.moving.fillna(False).astype(bool))):
    e, q = tables(L, name, drop); E += e; Q += q
pd.DataFrame(E).to_csv(OUT / "pixel_engines.csv", index=False); pd.DataFrame(Q).to_csv(OUT / "pixel_pairs.csv", index=False)
why = D[D.verdict.isin(["not measured", "not relocated"])].groupby(["arm", "verdict", "why", "stratum"]).size().unstack(fill_value=0); why.to_csv(OUT / "pixel_not_measured.csv")
pd.set_option("display.width", 250, "display.max_columns", 40); print(pd.DataFrame(rows).round(4).to_string()); print(pd.DataFrame(E).round(4).to_string()); print(pd.DataFrame(Q).round(4).to_string()); print(why.to_string())
