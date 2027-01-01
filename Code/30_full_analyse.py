"""Analysis of the full measurement. Written and hashed before the held-out websites were measured; the plan is Docs/Supplementary/Supplementary_full-measurement-and-heldout.md.
Usage: python 30_full_analyse.py <records .jsonl.gz or folder with w*.jsonl> <sample csv> <main|holdout> <outdir> [census_sites.csv]"""
import sys, json, gzip, glob, pathlib, itertools, collections, numpy as np, pandas as pd
from scipy.stats import binomtest
from statsmodels.stats.multitest import multipletests
from rules import shared, native, MAP
SRC, SET, OUT = sys.argv[1], sys.argv[3], pathlib.Path(sys.argv[4]); B, SEED, THREE = 2000, 20270616, ("axe", "ibm", "hcs"); LIMIT = 0.0124   # upper exact 95% limit of a reload in the main sample
LH = json.load(open(pathlib.Path(__file__).parent / "lighthouse-weights.json"))["weights"]
def records():
    for f in ([SRC] if SRC.endswith(".gz") else sorted(glob.glob(SRC + "/w*.jsonl"))):
        for l in (gzip.open(f, "rt", encoding="utf8") if f.endswith(".gz") else open(f, encoding="utf8")):
            try: yield json.loads(l)
            except ValueError: pass
def apca(fg, bg):                                            # APCA 0.0.98G-4g lightness contrast, from the published constants
    y = lambda c: sum(k * (v / 255) ** 2.4 for k, v in zip((.2126729, .7151522, .0721750), c)); soft = lambda v: v + (.022 - v) ** 1.414 if v < .022 else v; t, b = soft(y(fg)), soft(y(bg))
    if abs(b - t) < .0005: return 0.
    c = (b ** .56 - t ** .57) * 1.14 if b > t else (b ** .65 - t ** .62) * 1.14; return 0. if abs(c) < .1 else (c - .027 if c > 0 else c + .027) * 100
ARMS = ["axe, as shipped", "axe, as rgb", "ibm, as shipped", "ibm, as rgb", "hcs, as shipped", "hcs, as rgb", "alfa, as shipped", "alfa, unknown rules removed", "qualweb, as shipped"]
def contrast(r):
    """arm -> {uid: outcome}, strongest outcome per element"""
    o = {}
    for a in ARMS:
        e, lab = a.split(", "); d = o[a] = {}
        if e in THREE: rows = [(x[2], x[1] if not (e == "hcs" and x[1] == "F" and MAP[e](x[0], x[3]) != "contrast") else "U") for x in r["scroll" if lab == "as shipped" else "rgb"][e]["rows"] if MAP[e](x[0], x[3]) == "contrast" or (e == "hcs" and "1_4_3" in x[0])]
        elif e == "alfa": rows = [(x[2], x[1]) for x in r["alfa" if lab == "as shipped" else "alfa_fixed"].get("rows", []) if x[0] == "r69"]
        else: rows = [(x[2], x[1]) for x in r["qw"].get("rows", []) if x[0] == "QW-ACT-R37"]
        for u, c in rows:
            if "-PUF".index(c) > "-PUF".index(d.get(u, "-")): d[u] = c
    return o
NAMED = {"button": "button", "link": "link", "textbox": "label", "searchbox": "label", "combobox": "label", "listbox": "label", "checkbox": "label", "radio": "label", "switch": "label", "slider": "label", "spinbutton": "label", "image": "alt", "img": "alt"}
site, el, nm, info, why = {}, [], [], [], {}
for r in records():
    s = r["site"]; bad = r.get("err") or next((f"{k}/{e}" for k in ("load", "scroll", "rgb") for e in THREE if k in r and "rows" not in r[k][e]), None) or ("blank page" if r["census"]["text"] == 0 else None)
    if bad: why[s] = str(bad)[:80]; continue
    why.pop(s, None); c = contrast(r); m = site[s] = dict(dom=r["census"]["dom"], text=r["own"])
    for k in ("load", "scroll"): m.update({f"{k} {e}": len(native(r[k][e]["rows"])) for e in THREE})
    four = {e: {x for x in shared(e, r["scroll"][e]["rows"]) if x[0] != "contrast"} for e in THREE}
    for k, arm in (("scroll", "as shipped"), ("rgb", "as rgb")): m.update({f"shared {e}, {arm}": len(four[e] | {x for x in shared(e, r[k][e]["rows"]) if x[0] == "contrast"}) for e in THREE})
    f, p = (sum(LH.get(x, 0) for x in r["axe_rules"][k]) for k in ("F", "P")); u = sum(LH.get(x, 0) for x in r["axe_rules"]["U"] if x not in r["axe_rules"]["F"] and x not in r["axe_rules"]["P"]); m["lighthouse"] = round(100 * (p - sum(LH.get(x, 0) for x in r["axe_rules"]["P"] if x in r["axe_rules"]["F"]) + u) / max(1, f + p - sum(LH.get(x, 0) for x in r["axe_rules"]["P"] if x in r["axe_rules"]["F"]) + u))
    for a in ARMS: m[a] = sum(v == "F" for v in c[a].values()); m[a + ", with review"] = sum(v in "FU" for v in c[a].values())
    for i in r["items"]: el.append((s, i["uid"], i.get("ratio"), i.get("thr"), i.get("p05"), i.get("p95"), bool(i.get("disabled")), bool(i.get("ariaHidden")), bool(i.get("pictograph")), bool(i.get("moving")), bool(i.get("bgImage")), i.get("css"), i.get("how"), i.get("again"), i.get("why"), i.get("px"), bool(i.get("bold")), str(i.get("fg")), str(i.get("bg")), apca(i["fg"], i["bg"]) if i.get("ratio") else np.nan, "".join(c[a].get(i["uid"], "-") for a in ARMS)))
    if isinstance(r["names"], list):
        got = {e: {(q, u) for q, u in shared(e, r["scroll"][e]["rows"]) if q != "contrast"} for e in THREE}; seen = {x[0]: x for x in r["names"]}
        for u, x in seen.items():
            if NAMED.get(x[1]) and x[6] and not x[7] and (NAMED[x[1]] != "alt" or x[3] == "IMG"): nm.append((s, u, NAMED[x[1]], x[2] == 0, x[5], *[any((q, u) in got[e] for q in ("alt", "label", "button", "link")) for e in THREE]))
        info.append(dict(site=s, alfa_sheets=len(r["alfa"].get("sheets", [])), alfa_empty=sum(x == 0 for x in r["alfa"].get("sheets", [])), alfa_error=r["alfa"].get("err"), alfa_fixed_error=r["alfa_fixed"].get("err"), qualweb_error=r["qw"].get("err"), **{f"removed {k}": v for k, v in r["alfa_cut"].items() if isinstance(v, int)}))
E = pd.DataFrame(el, columns="site uid ratio thr p05 p95 disabled ariaHidden pictograph moving bgImage css how again why px bold fg bg apca said".split()); E["ratio"] = pd.to_numeric(E.ratio); E["measured"] = E.ratio.notna(); E["below"] = (E.ratio < E.thr) & ~E.disabled; E["soft"] = ((E.p05 < E.thr) & (E.p95 >= E.thr)) | ((E.ratio - E.thr).abs() < .1)
S, D = pd.DataFrame(site).T, pd.read_csv(sys.argv[2]); planned = len(D); D["a"], D["b"] = D.id + "_a", D.id + "_b"; D = D[D.a.isin(S.index) & D.b.isin(S.index)].reset_index(drop=True); E = E[E.site.isin(set(D.a) | set(D.b))]; E.to_csv(OUT / f"full_{SET}_elements.csv.gz", index=False)
# references: number of failing text elements per website
def per(mask): c = E[mask].groupby("site").size(); return S.index.to_series().map(c).fillna(0)
REF = {"pixels, all text": per(E.below), "not measured counted as below": per(E.below | ~E.measured), "without mixed or near-threshold": per(E.below & ~E.soft), "without hidden from assistive technology, pictographs, moving": per(E.below & ~E.ariaHidden & ~E.pictograph & ~E.moving), "APCA below 60 (45 for large text)": per(E.apca.abs() < np.where(E.thr == 3, 45, 60)),
       "style sheet calculation only": per((E.css < E.thr) & ~E.disabled), "distinct colour and size combinations": S.index.to_series().map(E[E.below].groupby("site")[["fg", "bg", "px", "bold"]].apply(lambda g: len(g.drop_duplicates()))).fillna(0), "share of the text": per(E.below) / S.text.clip(lower=1)}
class Sub:                                                    # one set of battles with its own prompt bootstrap
    def __init__(s, d): s.d = d; c, u = pd.factorize(d.prompt); s.w = np.random.default_rng(SEED).multinomial(len(u), np.full(len(u), 1 / len(u)), size=B)[:, c].astype(float); s.n = len(d)
    def dec(s, v, low=True): v = v if isinstance(v, pd.Series) else S[v]; x = np.sign(s.d.b.map(v).values.astype(float) - s.d.a.map(v).values.astype(float)); return x if low else -x
    def ci(s, num, den=None): num = np.asarray(num, float); den = np.ones(s.n) if den is None else np.asarray(den, float); v = (s.w @ num) / np.where(s.w @ den > 0, s.w @ den, np.nan); return (num.sum() / den.sum() if den.sum() else np.nan, *np.nanpercentile(v, [2.5, 97.5]))
    def change(s, x, y): x, y = np.asarray(x, bool), np.asarray(y, bool); a, b = int((x & ~y).sum()), int((y & ~x).sum()); return dict(before=int(x.sum()), after=int(y.sum()), **dict(zip(("change", "lo", "hi"), s.ci(y.astype(float) - x))), only_before=a, only_after=b, p=binomtest(a, a + b, .5).pvalue if a + b else 1.)
subs = {"all": D}
if SET == "holdout": subs = {"new prompts": D[~D.prompt_in_main], "all": D}
elif len(sys.argv) > 5: old = pd.read_csv(sys.argv[5]); seen = {x[:-2] for x in old[old["mode"] == "all"].site}; subs = {"all": D, "all text not measured before": D[~D.id.isin(seen)], "all text measured before": D[D.id.isin(seen)]}
rev, lad, bat, chg, tests = [], [], [], [], []
for name, d in subs.items():
    q = Sub(d.reset_index(drop=True)); three = lambda k: dict(zip(("rate", "lo", "hi"), q.ci(k))); one = np.ones(q.n)
    ref_axe = q.dec("load axe"); lh = q.dec("lighthouse", low=False)
    for lab, x in (("engine: axe-core to IBM", q.dec("load ibm")), ("engine: axe-core to HTML_CodeSniffer", q.dec("load hcs")), ("score: axe-core count to failures per 100 elements", q.dec(100 * S["load axe"] / S.dom)), ("score: axe-core count to Lighthouse score", lh), ("state: load to scrolled", q.dec("scroll axe"))): k = ref_axe * x == -1; both = (ref_axe != 0) & (x != 0); rev.append(dict(battles=name, contrast=lab, n=q.n, reversed=int(k.sum()), changed=int((ref_axe != x).sum()), **three(k), both_decide=int(both.sum()), rate_both=k.sum() / max(1, both.sum()), above_reload_limit=bool(q.ci(k)[1] > LIMIT)))
    r = {}
    for (e, f), arm in itertools.product(itertools.combinations(THREE, 2), ("as shipped", "as rgb")): r[e, f, arm] = q.dec(f"shared {e}, {arm}") * q.dec(f"shared {f}, {arm}") == -1
    for e, f in itertools.combinations(THREE, 2): lad.append(dict(battles=name, first=e, second=f, n=q.n, **q.change(r[e, f, "as shipped"], r[e, f, "as rgb"])))
    pairs = [(e, f) for e, f in itertools.combinations(("axe, as shipped", "ibm, as shipped", "hcs, as shipped", "alfa, as shipped", "alfa, unknown rules removed", "qualweb, as shipped"), 2)]; lad += [dict(battles=name, first=e, second=f, n=q.n, before=int((q.dec(e) * q.dec(f) == -1).sum()), ties_first=int((q.dec(e) == 0).sum()), ties_second=int((q.dec(f) == 0).sum()), kind="contrast only") for e, f in pairs]
    for ref, v in REF.items():
        y = q.dec(v); X = {a + s: q.dec(a + s) for a in ARMS for s in ("", ", with review")}
        for a, x in X.items(): both = (x != 0) & (y != 0); o = q.ci(x * y == -1); g = q.ci((x == y) & both, both); bat.append(dict(battles=name, reference=ref, rule=a, n=q.n, reference_ties=int((y == 0).sum()), same=int((x == y).sum()), opposite=int((x * y == -1).sum()), rule_ties_only=int(((x == 0) & (y != 0)).sum()), reference_ties_only=int(((x != 0) & (y == 0)).sum()), opposite_rate=o[0], opposite_lo=o[1], opposite_hi=o[2], both_decide=int(both.sum()), right_share=g[0], right_lo=g[1], right_hi=g[2]))
        for e, (s1, s2) in {"axe": ARMS[0:2], "ibm": ARMS[2:4], "hcs": ARMS[4:6], "alfa": ARMS[6:8]}.items():
            for w in ("", ", with review"): chg += [dict(battles=name, reference=ref, engine=e + w, outcome="opposite choice", n=q.n, **q.change(X[s1 + w] * y == -1, X[s2 + w] * y == -1)), dict(battles=name, reference=ref, engine=e + w, outcome="same choice", n=q.n, **q.change(X[s1 + w] == y, X[s2 + w] == y))]
rev, lad, bat, chg = map(pd.DataFrame, (rev, lad, bat, chg))
def pick(t, **k): return t.loc[np.logical_and.reduce([t[a] == b for a, b in k.items()])].iloc[0]
prim = next(iter(subs)) if SET == "holdout" or len(subs) == 1 else "all text not measured before"; base = dict(battles=prim, reference="pixels, all text"); T = {}
if SET == "holdout":
    T["IBM and HTML_CodeSniffer reverse more often once both read the colours"] = (pick(lad[lad.kind.isna()], battles=prim, first="ibm", second="hcs"), 1); T["axe-core and IBM reverse less often"] = (pick(lad[lad.kind.isna()], battles=prim, first="axe", second="ibm"), -1)
T["Alfa agrees with the pixels more often once it keeps the style sheet"] = (pick(chg, **base, engine="alfa", outcome="same choice"), 1); T["IBM contradicts the pixels less often once it reads the colours"] = (pick(chg, **base, engine="ibm", outcome="opposite choice"), -1); T["HTML_CodeSniffer contradicts the pixels more often"] = (pick(chg, **base, engine="hcs", outcome="opposite choice"), 1)
tests = pd.DataFrame([dict(battles=prim, prediction=k, **{c: v[c] for c in ("n", "before", "after", "change", "lo", "hi", "only_before", "only_after", "p")}, direction_as_predicted=bool(v.change * s > 0)) for k, (v, s) in T.items()]); tests["p_holm"] = multipletests(tests.p, method="holm")[1]; tests["supported"] = (tests.p_holm < .05) & tests.direction_as_predicted
# elements: what each engine finds and how much of it the pixels support, bootstrap over prompts of all battles
pr = pd.concat([D.set_index("a").prompt, D.set_index("b").prompt]); code, up = pd.factorize(pr); ix = pd.Series(code, index=pr.index); W = np.vstack([np.ones(len(up)), np.random.default_rng(SEED).multinomial(len(up), np.full(len(up), 1 / len(up)), size=B)]); g = E.site.map(ix).values
def tot(m): return W @ np.bincount(g[np.asarray(m)], minlength=len(up))
def share(a, b): v = tot(a) / np.where(tot(b) > 0, tot(b), np.nan); return (v[0], *np.nanpercentile(v[1:], [2.5, 97.5]))
eng = []; col = {a: E.said.str[k] for k, a in enumerate(ARMS)}
for a in ARMS:
    for w, ok in (("fails", "F"), ("fails or needs review", "FU"), ("passes", "P")): m = col[a].isin(list(ok)); s, f = share(m & E.below, m & E.measured), share(m & E.below, E.below); eng.append(dict(rule=a, says=w, elements=int(m.sum()), measured=int((m & E.measured).sum()), below=int((m & E.below).sum()), share_below=s[0], share_below_lo=s[1], share_below_hi=s[2], of_all_below=f[0], of_all_below_lo=f[1], of_all_below_hi=f[2]))
sh = [col[a] for a in ("axe, as shipped", "ibm, as shipped", "hcs, as shipped")]; anyF = np.logical_or.reduce([x == "F" for x in sh]); anyFU = np.logical_or.reduce([x.isin(["F", "U"]) for x in sh]); five = anyF | (col["alfa, as shipped"] == "F") | (col["qualweb, as shipped"] == "F")
for lab, m in (("below the threshold, failed by none of axe-core, IBM and HTML_CodeSniffer", ~anyF), ("below the threshold, neither failed nor sent to review by the three", ~anyFU), ("below the threshold, failed by none of the five engines", ~five)): v = share(m & E.below, E.below); eng.append(dict(rule=lab, says="", elements=int((m & E.below).sum()), of_all_below=v[0], of_all_below_lo=v[1], of_all_below_hi=v[2]))
M = pd.DataFrame(nm, columns="site uid check unnamed how axe ibm hcs".split()); M = M[M.site.isin(set(D.a) | set(D.b))]; name = [dict(check=c, engine=e, controls=len(t), without_name=int(t.unnamed.sum()), reported=int(t[e].sum()), reported_without_name=int((t[e] & t.unnamed).sum()), found=(t[e] & t.unnamed).sum() / max(1, t.unnamed.sum()), supported=(t[e] & t.unnamed).sum() / max(1, t[e].sum()), reported_named_only_by_placeholder_or_title=int((t[e] & ~t.unnamed & ~t.how.str.contains("[LAB]") & t.how.str.contains("[PT]")).sum())) for c, t in [("all", M), *M.groupby("check")] for e in THREE]
A = E[E.again.notna() & E.measured]; an = pd.to_numeric(A.again, errors="coerce"); C = E[E.css.notna() & E.measured]; I = pd.DataFrame(info); I = I[I.site.isin(set(D.a) | set(D.b))]
flow = dict(set=SET, battles_planned=planned, battles_analysed=len(D), prompts=int(D.prompt.nunique()), websites=len(D) * 2, websites_left_out=why, text_elements=len(E), measured=int(E.measured.sum()), below=int(E.below.sum()), not_measured=E[~E.measured].why.value_counts().to_dict(), measured_in_group=int((E.how == "group").sum()),
            repeated_singly=len(A), repeated_same_class=int(((an < A.thr) == (A.ratio < A.thr))[an.notna()].sum()), repeated_not_measured=int(an.isna().sum()), css_compared=len(C), css_same_class=int(((C.css < C.thr) == (C.ratio < C.thr)).sum()), css_median_relative_difference=float(((C.css - C.ratio).abs() / C.css).median()), alfa_sites=len(I), alfa_sites_with_an_emptied_sheet=int((I.alfa_empty > 0).sum()), removed_rule_types={c[8:]: int(I[c].fillna(0).gt(0).sum()) for c in I if c.startswith("removed ")}, errors={k: int(I[k].notna().sum()) for k in ("alfa_error", "alfa_fixed_error", "qualweb_error")})
json.dump(flow, open(OUT / f"full_{SET}_flow.json", "w"), indent=1); pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_colwidth", 70, "display.max_rows", 400)
for k, t in dict(tests=tests, reversals=rev, ladder=lad, battles=bat, changes=chg, engines=pd.DataFrame(eng), names=pd.DataFrame(name)).items(): t.to_csv(OUT / f"full_{SET}_{k}.csv", index=False); print(k, len(t)); print(t.head(12).round(4).to_string()) if k not in ("battles", "changes") else None
print(json.dumps({k: v for k, v in flow.items() if k != "websites_left_out"}, indent=1))
