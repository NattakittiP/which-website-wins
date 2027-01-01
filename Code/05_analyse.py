"""All analyses of the frozen protocol. Usage: python 05_analyse.py <workdir> <sample.csv> <outdir>"""
import sys, json, glob, pathlib, itertools, numpy as np, pandas as pd
from scipy.stats import binomtest, kendalltau
from statsmodels.stats.multitest import multipletests
from rules import shared, native, MAP
W, SAMPLE, OUT = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3]); OUT.mkdir(parents=True, exist_ok=True)
B, SEED, ENG = 2000, 20270616, ("axe", "ibm", "hcs"); FOUR = {"alt", "label", "button", "link"}

# ---------- scores per site and protocol ----------
def score(rows, e, scope):
    f = native(rows) if scope == "native" else {x for x in shared(e, rows) if scope == "shared" or x[0] in FOUR}
    return len(f), len({c for c, _ in f})
def cells(r):
    """(view, scheme, rep, state, engine, scope) -> (count, types, dom)"""
    k = (r["view"], r["scheme"], r["rep"])
    for st, cen in (("load", "census"), ("scroll", "census_s")):
        if st in r:
            for e in ENG:
                for sc in ("native", "shared", "four"): yield (*k, st, e, sc), (*score(r[st][e]["rows"], e, sc), r[cen]["dom"])
    if "rgb" in r:                                           # same page state as "scroll"; only the contrast rows are re-read
        for e in ENG:
            f = {x for x in shared(e, r["scroll"][e]["rows"]) if x[0] in FOUR} | {x for x in shared(e, r["rgb"][e]["rows"]) if x[0] == "contrast"}
            yield (*k, "rgb", e, "shared"), (len(f), len({c for c, _ in f}), r["census_s"]["dom"])
S, bad, elem, syn = {}, {}, [], []
NEED = {("d", "light", 0), ("m", "light", 0), ("d", "light", 1)}; got = {}
for f in glob.glob(W + "/audit_*.jsonl"):
    for r in map(json.loads, open(f, encoding="utf8")):
        k = (r["view"], r["scheme"], r["rep"]); blocks = [b for b in ("load", "scroll", "rgb") if b in r]
        why = r.get("err") or next((f"{b}/{e}: {r[b][e]['err']}" for b in blocks for e in ENG if "err" in r[b][e]), None) or ("blank page" if r["census"]["text"] == 0 else None) or ("missing block" if r["rep"] == 0 and len(blocks) < 3 else None)
        if why: bad[(r["site"], *k)] = why; continue
        got.setdefault(r["site"], set()).add(k); S.setdefault(r["site"], {}).update(cells(r))
        if k == ("d", "light", 0):
            for arm in ("scroll", "rgb"):
                fl = {e: {u for c, u in shared(e, r[arm][e]["rows"]) if c == "contrast"} for e in ENG}
                elem.append(dict(site=r["site"], arm=arm, text=r["census_s"]["text"], **{e: len(fl[e]) for e in ENG}, **{f"{a}&{b}": len(fl[a] & fl[b]) for a, b in itertools.combinations(ENG, 2)}, ibm_checked=len({x[2] for x in r[arm]["ibm"]["rows"] if MAP["ibm"](x[0], x[3]) == "contrast"})))
            t = sum(r["census_s"]["syn"].values()); syn.append(dict(site=r["site"], text=t, nonrgb=sum(v for q, v in r["census_s"]["syn"].items() if q != "rgb|rgb"), norm_failed=r["norm"]["failed"], errors=r["errors"], overflow_m=None))
D = pd.read_csv(SAMPLE); ok = {s for s, g in got.items() if NEED <= g}
D["valid"] = [f"{i}_a" in ok and f"{i}_b" in ok for i in D.id]
builds = pd.DataFrame([json.loads(l) for f in glob.glob(W + "/build_*.jsonl") for l in open(f, encoding="utf8")]).set_index("site").ok
long = pd.concat([D.assign(site=D.id + "_" + s, model=D["model_" + s]) for s in "ab"]); long["built"] = long.site.map(builds).fillna(False).astype(bool); long["audited"] = long.site.isin(ok)
long.groupby("model").agg(sites=("site", "size"), built=("built", "sum"), audited=("audited", "sum")).to_csv(OUT / "flow_by_model.csv")
pd.Series(bad, dtype=object).rename("reason").rename_axis(["site", "view", "scheme", "rep"]).to_csv(OUT / "failed_cells.csv")
flow = dict(battles_planned=len(D), sites_planned=2 * len(D), sites_built=int(long.built.sum()), sites_audited=int(long.audited.sum()), battles_valid=int(D.valid.sum()))
D = D[D.valid].reset_index(drop=True); flow["prompts_valid"] = int(D.prompt.nunique()); A, Bn = (D.id + "_a").tolist(), (D.id + "_b").tolist()

METRIC = {"count": lambda t: t[0], "density": lambda t: 100 * t[0] / t[2], "types": lambda t: t[1]}
def P(engine="axe", view="d", state="load", metric="count", scope="native", scheme="light", rep=0): return dict(engine=engine, view=view, state=state, metric=metric, scope=scope, scheme=scheme, rep=rep)
def vec(p):
    k = (p["view"], p["scheme"], p["rep"], p["state"], p["engine"], p["scope"]); g = METRIC[p["metric"]]
    a, b = (np.array([g(S[s][k]) for s in L], float) for L in (A, Bn)); return a, b
def dec(p): a, b = vec(p); return np.sign(b - a).astype(int)   # +1: site a has fewer, -1: site b, 0: tie

# ---------- prompt-cluster bootstrap weights, shared by every estimate ----------
rng = np.random.default_rng(SEED); code, up = pd.factorize(D.prompt); WT = rng.multinomial(len(up), np.full(len(up), 1 / len(up)), size=B)[:, code].astype(float)
def boot(x): v = WT @ x / WT.sum(1); return np.percentile(v, [2.5, 97.5])
def ci(x): x = np.asarray(x, float); lo, hi = boot(x); return x.mean(), lo, hi

# ---------- site-level decisions ----------
def compare(name, p, q, family, floor=None):
    x, y = dec(p), dec(q); rev, chg = x * y == -1, x != y; f = np.zeros(len(x), bool) if floor is None else dec(floor[0]) * dec(floor[1]) == -1
    ex, lo, hi = ci(rev.astype(float) - f); n10, n01 = int((rev & ~f).sum()), int((f & ~rev).sum())
    a, b = vec(p); margin = np.abs(a - b); mv = margin[rev]; ya, yb = vec(q); pick = np.where(y > 0, a, np.where(y < 0, b, (a + b) / 2)); best = np.minimum(a, b); r = ci(pick - best)
    cr = ci(rev); cc = ci(chg)
    return dict(contrast=name, family=family, n=len(x), decisive_both=int(((x != 0) & (y != 0)).sum()), ties_ref=int((x == 0).sum()), ties_alt=int((y == 0).sum()), reversed=int(rev.sum()), rate=cr[0], rate_lo=cr[1], rate_hi=cr[2],
                changed=int(chg.sum()), changed_rate=cc[0], changed_lo=cc[1], changed_hi=cc[2], floor_reversed=int(f.sum()), excess=ex, excess_lo=lo, excess_hi=hi, p=binomtest(n10, n10 + n01, 0.5).pvalue if n10 + n01 else 1.0,
                median_margin_reversed=float(np.median(mv)) if len(mv) else np.nan, rev_margin_ge5=int((mv >= 5).sum()) if p["metric"] == "count" else np.nan, extra_failures=r[0], extra_lo=r[1], extra_hi=r[2])
R = P(); AA = (P(), P(rep=1)); rows = [compare("repeat of the same protocol", *AA, "floor")]
prim = {"engine: axe to IBM": P("ibm"), "engine: axe to HTMLCS": P("hcs"), "viewport: 1280 to 390 px": P(view="m"), "score: count to density": P(metric="density"), "state: load to scrolled": P(state="scroll")}
rows += [compare(k, R, q, "primary", AA) for k, q in prim.items()]
rows += [compare("scope: native to shared (axe)", R, P(scope="shared"), "secondary", AA), compare("score: count to failure types", R, P(metric="types"), "secondary", AA)]
for a, b in itertools.combinations(ENG, 2):                # attribution ladder, all in the scrolled state so that the rgb arm is comparable
    for lab, kw in (("native rules", dict(state="scroll")), ("shared checks", dict(state="scroll", scope="shared")), ("shared, colours as rgb", dict(state="rgb", scope="shared")), ("shared without contrast", dict(state="scroll", scope="four"))):
        rows.append(compare(f"{a} vs {b}: {lab}", P(a, **kw), P(b, **kw), "ladder"))
T = pd.DataFrame(rows); m = T.family == "primary"; T.loc[m, "p_holm"] = multipletests(T.loc[m, "p"], method="holm")[1]; T.to_csv(OUT / "site_decisions.csv", index=False)
lad = []                                                   # paired change in reversal rate when only the colour syntax changes
for a, b in itertools.combinations(ENG, 2):
    sh = dec(P(a, state="scroll", scope="shared")) * dec(P(b, state="scroll", scope="shared")) == -1; rg = dec(P(a, state="rgb", scope="shared")) * dec(P(b, state="rgb", scope="shared")) == -1
    sd = dec(P(a, state="scroll", scope="shared")) != dec(P(b, state="scroll", scope="shared")); rd = dec(P(a, state="rgb", scope="shared")) != dec(P(b, state="rgb", scope="shared"))
    e = ci(sh.astype(float) - rg); d = ci(sd.astype(float) - rd); x, y = int((sh & ~rg).sum()), int((rg & ~sh).sum()); lad.append(dict(pair=f"{a} vs {b}", reversed_as_shipped=int(sh.sum()), reversed_rgb=int(rg.sum()), drop=e[0], lo=e[1], hi=e[2], p=binomtest(x, x + y, 0.5).pvalue if x + y else 1.0, disagree_as_shipped=int(sd.sum()), disagree_rgb=int(rd.sum()), disagree_drop=d[0], disagree_lo=d[1], disagree_hi=d[2], n=len(D)))
L = pd.DataFrame(lad); L["p_holm"] = multipletests(L.p, method="holm")[1]; L.to_csv(OUT / "colour_syntax_ladder.csv", index=False)

# ---------- whole grid: how often do all protocols agree ----------
grid = [P(e, v, "load", mt, sc) for e in ENG for v in "dm" for mt in METRIC for sc in ("native", "shared")]; G = np.array([dec(p) for p in grid])
hi_, lo_ = (G == 1).sum(0), (G == -1).sum(0); both = (hi_ > 0) & (lo_ > 0); una = (hi_ == len(grid)) | (lo_ == len(grid))
pd.DataFrame([dict(protocols=len(grid), n=len(D), contested=int(both.sum()), contested_rate=ci(both)[0], lo=ci(both)[1], hi=ci(both)[2], unanimous=int(una.sum()), unanimous_rate=ci(una)[0], ulo=ci(una)[1], uhi=ci(una)[2])]).to_csv(OUT / "grid_agreement.csv", index=False)

# ---------- model rankings: Bradley-Terry on within-battle decisions, tie = half ----------
models = sorted(set(D.model_a) | set(D.model_b)); ix = {k: i for i, k in enumerate(models)}; ia, ib = D.model_a.map(ix).values, D.model_b.map(ix).values; X = np.zeros((len(D), len(models))); X[np.arange(len(D)), ia] = 1; X[np.arange(len(D)), ib] = -1
def bt(y, w):                                              # y in {0, .5, 1}; small ridge keeps separated models finite
    t = np.zeros(len(models))
    for _ in range(25):
        p = 1 / (1 + np.exp(-X @ t)); st = np.linalg.solve((X * (w * p * (1 - p))[:, None]).T @ X + 0.1 * np.eye(len(t)), X.T @ (w * (y - p)) - 0.1 * t); t += st
        if np.abs(st).max() < 1e-6: break
    return t
Bm = 500; cols = {"reference": R, "repeat": P(rep=1), **prim, "scope: native to shared (axe)": P(scope="shared"), "IBM, colours as rgb": P("ibm", state="rgb", scope="shared"), "HTMLCS, colours as rgb": P("hcs", state="rgb", scope="shared"), "axe, colours as rgb": P(state="rgb", scope="shared"), "IBM, shared": P("ibm", state="scroll", scope="shared"), "HTMLCS, shared": P("hcs", state="scroll", scope="shared"), "axe, shared": P(state="scroll", scope="shared")}
Y = {k: (dec(p) + 1) / 2 for k, p in cols.items()}; full = {k: bt(y, np.ones(len(D))) for k, y in Y.items()}; BT = {k: np.array([bt(y, w) for w in WT[:Bm]]) for k, y in Y.items()}
def pairrow(name, a, b, floor=True):
    fa, fb = full[a], full[b]; tb = [kendalltau(x, y)[0] for x, y in zip(BT[a], BT[b])]; iu = np.triu_indices(len(models), 1); g = lambda t: (t[..., :, None] - t[..., None, :])[..., iu[0], iu[1]]
    ga, gb = g(fa), g(fb); sa, sb, sd = g(BT[a]).std(0), g(BT[b]).std(0), (g(BT[a]) - g(BT[b])).std(0); from_z = lambda z: multipletests(2 * (1 - __import__("scipy.stats", fromlist=["norm"]).norm.cdf(np.abs(z))), method="holm")[0]
    sig = from_z(np.divide(ga - gb, sd, out=np.zeros_like(ga), where=sd > 1e-12)); ra, rb = from_z(ga / sa), from_z(gb / sb); oa, ob = np.argsort(-fa), np.argsort(-fb); rk = lambda o: {m: i for i, m in enumerate(o)}
    return dict(contrast=name, tau=kendalltau(fa, fb)[0], tau_lo=np.percentile(tb, 2.5), tau_hi=np.percentile(tb, 97.5), top1_ref=models[oa[0]], top1_alt=models[ob[0]], top3_overlap=len(set(oa[:3]) & set(ob[:3])), max_rank_move=max(abs(rk(oa)[i] - rk(ob)[i]) for i in range(len(models))), pair_sign_flips=int((ga * gb < 0).sum()), gap_changes_holm=int(sig.sum()), separable_reversals=int((ra & rb & (ga * gb < 0)).sum()), pairs=len(ga))
rk = [pairrow(k, "reference", k) for k in cols if k not in ("reference",) and "colours" not in k and ", shared" not in k]
rk += [pairrow(f"{a} vs {b}: {t.strip(', ')}", a + t, b + t) for a, b in (("axe", "IBM"), ("axe", "HTMLCS"), ("IBM", "HTMLCS")) for t in (", shared", ", colours as rgb")]
half = []                                                  # prompt-resampling floor: two disjoint halves of the prompts, same protocol
for _ in range(Bm): h = rng.random(len(up))[code] < 0.5; half.append(kendalltau(bt(Y["reference"], h * 1.0), bt(Y["reference"], (~h) * 1.0))[0])
rk.append(dict(contrast="same protocol, disjoint prompt halves", tau=np.median(half), tau_lo=np.percentile(half, 2.5), tau_hi=np.percentile(half, 97.5)))
fb = [kendalltau(full["reference"], t)[0] for t in BT["reference"]]; rk.append(dict(contrast="same protocol, prompt bootstrap", tau=np.median(fb), tau_lo=np.percentile(fb, 2.5), tau_hi=np.percentile(fb, 97.5)))
pd.DataFrame(rk).to_csv(OUT / "model_rankings.csv", index=False)
pd.DataFrame({k: pd.Series(v, index=models) for k, v in full.items()}).assign(sites=pd.concat([D.model_a, D.model_b]).value_counts()).rename_axis("model").to_csv(OUT / "model_strengths.csv")

# ---------- colour syntax and element-level contrast agreement ----------
keep = set(A) | set(Bn); E = pd.DataFrame(elem); E = E[E.site.isin(keep)]; Y2 = pd.DataFrame(syn); Y2 = Y2[Y2.site.isin(keep)]; E.to_csv(OUT / "contrast_by_site.csv", index=False)
Y2 = Y2.merge(long[["site", "model"]].drop_duplicates()).assign(share=lambda d: d.nonrgb / d.text.clip(lower=1)); Y2.to_csv(OUT / "colour_syntax_by_site.csv", index=False)
Y2.groupby("model").agg(sites=("site", "size"), mean_share=("share", "mean"), text=("text", "sum"), nonrgb=("nonrgb", "sum")).to_csv(OUT / "colour_syntax_by_model.csv")
ag = [dict(arm=arm, pair=f"{a} vs {b}", total_a=int(g[a].sum()), total_b=int(g[b].sum()), both=int(g[f"{a}&{b}"].sum()), jaccard=g[f"{a}&{b}"].sum() / (g[a].sum() + g[b].sum() - g[f"{a}&{b}"].sum()), text=int(g.text.sum()), sites_a=int((g[a] > 0).sum()), sites_b=int((g[b] > 0).sum()), sites=len(g), ibm_checked=int(g.ibm_checked.sum())) for arm, g in E.groupby("arm") for a, b in itertools.combinations(ENG, 2)]
pd.DataFrame(ag).to_csv(OUT / "contrast_agreement.csv", index=False)
flow.update(sites_with_nonrgb_text=int((Y2.nonrgb > 0).sum()), text_elements=int(Y2.text.sum()), nonrgb_text=int(Y2.nonrgb.sum()), norm_failed=int(Y2.norm_failed.sum()), sites_with_script_errors=int((Y2.errors > 0).sum()))

# ---------- dark scheme, sites whose built CSS contains the media query in both arms of the battle ----------
dk = ("d", "dark", 0); w = [i for i, (a, b) in enumerate(zip(A, Bn)) if dk in got[a] or dk in got[b]]; g = lambda s, k: S[s][(*k, "load", "axe", "native")][0]; n0 = ("d", "light", 0)
x = np.array([np.sign(g(Bn[i], n0) - g(A[i], n0)) for i in w]); y = np.array([np.sign(g(Bn[i], dk if dk in got[Bn[i]] else n0) - g(A[i], dk if dk in got[A[i]] else n0)) for i in w]); flow.update(dark_battles=len(w), dark_reversed=int((x * y == -1).sum()))
print(json.dumps(flow, indent=1)); json.dump(flow, open(OUT / "flow.json", "w"), indent=1)
