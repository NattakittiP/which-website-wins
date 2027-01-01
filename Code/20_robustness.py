"""Exploratory robustness checks chosen in the second review, after all results were known. Usage: python 20_robustness.py <results dir> <audit workdir>
1 pixel reference built without the engine under test  2 correctness among battles where engine and reference both decide  3 one battle per prompt, no duplicated websites
4 reversals with a minimum margin under both protocols  5 disagreement between engines against chance  6 shares averaged over sites instead of elements"""
import sys, json, glob, pathlib, numpy as np, pandas as pd
from scipy.stats import binomtest
R = pathlib.Path(sys.argv[1]); W = sys.argv[2]; ENG = ("axe", "ibm", "hcs"); B, SEED = 2000, 20270616
I = pd.read_csv(R / "census_elements.csv", low_memory=False); F = I[I.flagged]; S = pd.read_csv(R / "sample.csv")
bad = {s[:-2] for s in json.load(open(R / "census_flow.json"))["site_errors"]}; ok = set(pd.read_csv(R / "contrast_by_site.csv").site.str[:-2]); D = S[S.id.isin(ok)].reset_index(drop=True); P = D[~D.id.isin(bad)].reset_index(drop=True)
def boot(d): c, u = pd.factorize(d.prompt); return np.random.default_rng(SEED).multinomial(len(u), np.full(len(u), 1 / len(u)), size=B)[:, c].astype(float)
def ci(num, den, w): v = (w @ np.asarray(num, float)) / (w @ np.asarray(den, float)); lo, hi = np.nanpercentile(v, [2.5, 97.5]); return np.sum(num) / np.sum(den), lo, hi
def dec(m, d): c = F[m].groupby("site").size(); return np.sign((d.id + "_b").map(c).fillna(0).values - (d.id + "_a").map(c).fillna(0).values)
wP, one = boot(P), np.ones(len(P)); y = dec(F.below, P); o = []
for e in ENG:
    oth = [x for x in ENG if x != e]; z = dec(F.below & F[[f"{x}_{a}" for x in oth for a in "sr"]].any(axis=1), P); opp = {}
    for ref, r in (("all three engines", y), ("the other two engines", z)):
        for a, lab in (("s", "as shipped"), ("r", "as rgb")):
            x = dec(F[f"{e}_{a}"], P); both = (x != 0) & (r != 0); good = both & (x == r); opp[a] = x * r == -1; q = ci(good, both, wP); s = ci(x == r, one, wP); k = ci(opp[a], one, wP)
            o.append(dict(reference=ref, engine=e, colours=lab, n=len(P), reference_ties=int((r == 0).sum()), same=int((x == r).sum()), opposite=int(opp[a].sum()), opposite_rate=k[0], opposite_lo=k[1], opposite_hi=k[2], both_decide=int(both.sum()), right=int(good.sum()), right_share=q[0], right_lo=q[1], right_hi=q[2], same_rate=s[0], same_lo=s[1], same_hi=s[2]))
        d = ci(opp["s"].astype(float) - opp["r"], one, wP); n10, n01 = int((opp["s"] & ~opp["r"]).sum()), int((opp["r"] & ~opp["s"]).sum()); o[-1].update(drop=d[0], drop_lo=d[1], drop_hi=d[2], p=binomtest(n10, n10 + n01, .5).pvalue if n10 + n01 else 1.)
        rs, rr = [dec(F[f"{e}_{a}"], P) for a in "sr"]; bs, br = (rs != 0) & (r != 0), (rr != 0) & (r != 0); v = (wP @ (br & (rr == r))) / (wP @ br) - (wP @ (bs & (rs == r))) / (wP @ bs); o[-1].update(right_gain=o[-1]["right_share"] - o[-2]["right_share"], gain_lo=np.percentile(v, 2.5), gain_hi=np.percentile(v, 97.5))
pd.DataFrame(o).to_csv(R / "robust_reference.csv", index=False)
C = {}
for f in glob.glob(W + "/audit_*.jsonl"):
    for r in (json.loads(l) for l in open(f, encoding="utf8") if '"view":"d","scheme":"light","rep":0' in l[:200]):
        if r["site"][:-2] in ok: C[r["site"]] = [len({(x[0], x[2]) for x in r["load"][e]["rows"] if x[1] == "F"}) for e in ENG]
G = np.array([[C[i + "_b"][k] - C[i + "_a"][k] for k in range(3)] for i in D.id]); dup = pd.read_csv(R / "stack_by_site.csv"); dup = set(dup[dup.same_source_as_other].site); wD = boot(D); t = []
uniq = np.array([(i + "_a") not in dup and (i + "_b") not in dup for i in D.id]); first = ~D.prompt.duplicated().values
for k, e in ((1, "ibm"), (2, "hcs")):
    rev = G[:, 0] * G[:, k] < 0; c = ci(rev, np.ones(len(D)), wD); t.append(dict(check="all battles", engine=e, n=len(D), reversed=int(rev.sum()), rate=c[0], lo=c[1], hi=c[2]))
    for lab, m in (("one battle per prompt", first), ("no website with the same source as another", uniq)): t.append(dict(check=lab, engine=e, n=int(m.sum()), reversed=int(rev[m].sum()), rate=rev[m].mean()))
    for g in (2, 5, 10, 20):
        m = (np.abs(G[:, 0]) >= g) & (np.abs(G[:, k]) >= g); c = ci(rev & m, m, wD); t.append(dict(check=f"both margins at least {g}", engine=e, n=int(m.sum()), reversed=int((rev & m).sum()), rate=c[0], lo=c[1], hi=c[2]))
    m = (G[:, 0] != 0) & (G[:, k] != 0); c = ci(rev & m, m, wD); a, b = G[m, 0] > 0, G[m, k] > 0; ex = a.mean() * (1 - b.mean()) + b.mean() * (1 - a.mean()); t.append(dict(check="both engines decide", engine=e, n=int(m.sum()), reversed=int((rev & m).sum()), rate=c[0], lo=c[1], hi=c[2], chance=ex, kappa=1 - c[0] / ex))
pd.DataFrame(t).to_csv(R / "robust_reversals.csv", index=False)
M = F[F.below].groupby("site"); q = []
for e in ENG:
    for a, lab in (("s", "as shipped"), ("r", "as rgb")): v = M[f"{e}_{a}"].mean(); q.append(dict(engine=e, colours=lab, sites=len(v), mean_found_per_site=v.mean(), median=v.median(), element_share=F[F.below][f"{e}_{a}"].mean(), sites_nothing_found=int((v == 0).sum())))
n = M.size().sort_values(ascending=False); pd.DataFrame(q).assign(top10_sites_share=n[:10].sum() / n.sum(), top1pct_sites_share=n[:round(len(n) / 100)].sum() / n.sum()).to_csv(R / "robust_site_average.csv", index=False)
b = pd.read_csv(R / "census_battles.csv").query("analysis=='main'").set_index(["colours", "rule"])   # the first reference must reproduce the main analysis
for r in o:
    if r["reference"] == "all three engines": assert (r["same"], r["opposite"]) == (b.same[r["colours"], r["engine"]], b.opposite[r["colours"], r["engine"]])
T = pd.read_csv(R / "site_decisions.csv").set_index("contrast").reversed; assert [x["reversed"] for x in t if x["check"] == "all battles"] == [T["engine: axe to IBM"], T["engine: axe to HTMLCS"]]
pd.set_option("display.width", 250, "display.max_columns", 40); [print(pd.read_csv(R / f"robust_{f}.csv").round(4).to_string()) for f in ("reference", "reversals", "site_average")]
