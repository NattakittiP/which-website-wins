"""Rendered-pixel census: engines against measured contrast, per element and per battle.
Usage: python 15_census_analyse.py <census prefix> <main sample.csv> <outdir> [pixel_elements.csv]"""
import sys, json, glob, pathlib, itertools, numpy as np, pandas as pd
from scipy.stats import binomtest
from statsmodels.stats.multitest import multipletests
np.seterr(all="ignore"); PRE, SAMPLE, OUT = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3]); ENG = ("axe", "ibm", "hcs"); ARM = {"s": "as shipped", "r": "as rgb"}; B, SEED = 2000, 20270616
R = [json.loads(l) for f in glob.glob(PRE + "_*.jsonl") for l in open(f, encoding="utf8")]; R = {r["site"]: r for r in R}; ok = {s for s, r in R.items() if not r.get("err")}
D = pd.read_csv(SAMPLE); D = D[(D.id + "_a").isin(ok) & (D.id + "_b").isin(ok)].reset_index(drop=True); prompt = {f"{i}_{s}": p for i, p in zip(D.id, D.prompt) for s in "ab"}
KEEP = ("uid", "s", "r", "tag", "px", "bold", "thr", "disabled", "ariaHidden", "clipText", "bgImage", "moving", "pictograph", "ratio", "p05", "p95", "core", "fg", "bg", "why")
I = pd.DataFrame([dict(site=s, mode=R[s]["mode"], **{k: i.get(k) for k in KEEP}) for s in prompt for i in R[s]["items"]]); I["ratio"] = I.ratio.astype(float)
I["verdict"] = np.select([I.ratio.isna(), I.ratio >= I.thr, I.disabled.fillna(False).astype(bool)], ["not measured", "above", "exempt"], "below"); I["below"] = I.verdict == "below"; I["nm"] = I.verdict == "not measured"
I["soft"] = ((I.p05 < I.thr) & (I.p95 >= I.thr)) | ((I.ratio - I.thr).abs() < .1)
for a in ARM:
    for k, e in enumerate(ENG): I[f"{e}_{a}"] = I[a].str[k] == "F"
    I[f"any_{a}"] = I[[f"{e}_{a}" for e in ENG]].any(axis=1); I[f"two_{a}"] = I[[f"{e}_{a}" for e in ENG]].sum(axis=1) >= 2
I["flagged"] = I.any_s | I.any_r; I.to_csv(OUT / "census_elements.csv", index=False)
# prompt-cluster bootstrap, one weight per prompt, shared by all estimates; row 0 is the observed data
up = sorted(set(D.prompt)); W = np.vstack([np.ones(len(up)), np.random.default_rng(SEED).multinomial(len(up), np.full(len(up), 1 / len(up)), size=B)]); ix = {p: k for k, p in enumerate(up)}; sp = {s: ix[p] for s, p in prompt.items()}
def tot(x, site): return W @ np.bincount([sp[s] for s in site], weights=np.asarray(x, float), minlength=len(up)) if len(x) else np.zeros(B + 1)
def ci(v, n): b = v[1:][np.isfinite(v[1:])]; return dict(zip((n, n + "_lo", n + "_hi"), (v[0], *np.percentile(b, [2.5, 97.5])))) if len(b) else {n: np.nan}
RULES = (*ENG, "any", "two")
def engines(F, name):
    o = []; allb = tot(F.below, F.site)
    for a, e in itertools.product(ARM, RULES):
        g = F[F[f"{e}_{a}"]]; b, m = tot(g.below, g.site), tot(~g.nm, g.site)
        with np.errstate(all="ignore"): o.append(dict(analysis=name, colours=ARM[a], rule=e, reported=len(g), below=int(g.below.sum()), exempt=int((g.verdict == "exempt").sum()), above=int((g.verdict == "above").sum()), not_measured=int(g.nm.sum()), **ci(b / m, "confirmed"), **ci(b / allb, "found"), all_below=int(allb[0])))
    return o
F = I[I.flagged]; E = engines(F, "main") + engines(F[~F.soft], "without mixed or near-threshold") + engines(F[~F.moving.fillna(False).astype(bool)], "without moving")
pd.DataFrame(E).to_csv(OUT / "census_engines.csv", index=False)
# why a confirmed failure is missing from an engine's report as shipped
T = F[F.below]; pd.DataFrame([dict(engine=e, below=len(T), reported=int(T[f"{e}_s"].sum()), only_as_rgb=int((~T[f"{e}_s"] & T[f"{e}_r"]).sum()), in_neither=int((~T[f"{e}_s"] & ~T[f"{e}_r"]).sum()), lost_by_rewrite=int((T[f"{e}_s"] & ~T[f"{e}_r"]).sum())) for e in ENG]).to_csv(OUT / "census_missed.csv", index=False)
F.groupby(["s", "r", "verdict"]).size().unstack(fill_value=0).to_csv(OUT / "census_patterns.csv"); F[F.nm].groupby("why").size().rename("elements").to_csv(OUT / "census_not_measured.csv")
# text that no engine reports: random elements on the sites in mode "all", weighted back to all such elements of the site
sub = sorted(s for s in prompt if R[s]["mode"] == "all"); O = I[I.site.isin(sub) & ~I.flagged].copy(); cnt = O.site.value_counts(); O["w"] = O.site.map(lambda s: R[s]["others"] / cnt[s]); G = F[F.site.isin(sub)]; u, fb = tot(O.w * O.below, O.site), tot(G.below, G.site); miss = []
if len(O):
    for lab, v in (("share of unreported text that is below", u / tot(O.w * ~O.nm, O.site)), ("share of all below text that no engine reports", u / (u + fb))): miss.append(dict(quantity=lab, sites=len(sub), elements=len(O), text_represented=sum(R[s]["others"] for s in sub), measured=int((~O.nm).sum()), below=int(O.below.sum()), **ci(v, "value")))
    for a, e in itertools.product(ARM, RULES): miss.append(dict(quantity=f"share of all below text found by {e}, {ARM[a]}", sites=len(sub), **ci(tot(G[G[f'{e}_{a}']].below, G[G[f'{e}_{a}']].site) / (u + fb), "value")))
pd.DataFrame(miss).to_csv(OUT / "census_unreported.csv", index=False)
# battles: the reference prefers the website with fewer elements measured below the threshold
def side(cnt, d): c = lambda x: np.array([cnt.get(i + x, 0) for i in d.id], float); return c("_a"), c("_b")
def dec(cnt, d): a, b = side(cnt, d); return np.sign(b - a)
def battles(d, ref, name):
    w = W[:, d.prompt.map(ix)]; f = lambda x: (w @ np.asarray(x, float)) / w.sum(1); y = dec(ref, d); ra, rb = side(ref, d); o, opp = [], {}
    for a, e in itertools.product(ARM, RULES):
        x = dec(F[F[f"{e}_{a}"]].groupby("site").size().to_dict(), d); opp[a, e] = x * y == -1; cost = np.where(x > 0, ra, np.where(x < 0, rb, (ra + rb) / 2)) - np.minimum(ra, rb)
        o.append(dict(analysis=name, colours=ARM[a], rule=e, n=len(d), reference_ties=int((y == 0).sum()), same=int((x == y).sum()), opposite=int(opp[a, e].sum()), rule_ties_only=int(((x == 0) & (y != 0)).sum()), reference_ties_only=int(((x != 0) & (y == 0)).sum()), **ci(f(opp[a, e]), "opposite_rate"), **ci(f(x == y), "same_rate"), **ci(f(cost), "extra_below")))
    q = []
    for e in RULES: s, r = opp["s", e], opp["r", e]; n10, n01 = int((s & ~r).sum()), int((r & ~s).sum()); q.append(dict(analysis=name, rule=e, opposite_shipped=int(s.sum()), opposite_rgb=int(r.sum()), **ci(f(s.astype(float) - r), "drop"), fixed=n10, broken=n01, p=binomtest(n10, n10 + n01, .5).pvalue if n10 + n01 else 1.))
    return o, q
ref = F[F.below].groupby("site").size().to_dict(); hi = F[F.below | F.nm].groupby("site").size().to_dict(); hard = F[F.below & ~F.soft].groupby("site").size().to_dict(); P, Q = [], []
full = {s: ref.get(s, 0) + float((O[O.site == s].w * O[O.site == s].below).sum()) for s in sub}; ds = D[(D.id + "_a").isin(sub) & (D.id + "_b").isin(sub)]
for d, r, n in ((D, ref, "main"), (D, hi, "not measured counted as below"), (D, hard, "without mixed or near-threshold"), (ds, ref, "subset, reported text only"), (ds, full, "subset, all text")):
    if len(d): p, q = battles(d, r, n); P += p; Q += q
Q = pd.DataFrame(Q); m = (Q.analysis == "main") & Q.rule.isin(ENG); Q.loc[m, "p_holm"] = multipletests(Q.loc[m, "p"], method="holm")[1]; pd.DataFrame(P).to_csv(OUT / "census_battles.csv", index=False); Q.to_csv(OUT / "census_battles_rgb.csv", index=False)
flow = dict(battles=len(D), sites=len(prompt), site_errors=sorted(set(R) - ok), flagged=len(F), lost=sum(R[s].get("lost", 0) for s in prompt), measured=int((~F.nm).sum()), below=int(F.below.sum()), subset_sites=len(sub), other_measured=int((~O.nm).sum()) if len(O) else 0)
if len(sys.argv) > 4:                                       # same elements in the separate sample run
    X = pd.read_csv(sys.argv[4], dtype={"uid": str}).dropna(subset=["ratio"]).drop_duplicates(["site", "uid"]).merge(I.assign(uid=I.uid.astype(str)).dropna(subset=["ratio"])[["site", "uid", "ratio", "verdict"]], on=["site", "uid"], suffixes=("", "_c")); flow.update(repeated=len(X), repeat_same_class=int((X.verdict == X.verdict_c).sum()), repeat_max_abs_diff_p95=float((X.ratio - X.ratio_c).abs().quantile(.95)))
json.dump(flow, open(OUT / "census_flow.json", "w"), indent=1); print(json.dumps(flow, indent=1)); pd.set_option("display.width", 260, "display.max_columns", 40); [print(pd.read_csv(OUT / f).round(4).to_string()) for f in ("census_engines.csv", "census_missed.csv", "census_unreported.csv", "census_battles.csv", "census_battles_rgb.csv", "census_not_measured.csv")]
