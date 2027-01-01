"""Ordinary reload variation against the effect of the protocol. Usage: python 21_reload_analyse.py <results dir> <audit workdir> <reload prefix>
Rule fixed in Results/reload_freeze_hashes.txt before the run. Writes site_counts.csv, reload_decisions.csv, reload_excess.csv, reload_sites.csv."""
import sys, json, glob, pathlib, numpy as np, pandas as pd
from scipy.stats import binomtest
from statsmodels.stats.multitest import multipletests
from rules import native
R, W, PRE = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]; ENG, NAME, B, SEED = ("axe", "ibm", "hcs"), dict(axe="axe-core", ibm="IBM", hcs="HTML_CodeSniffer"), 2000, 20270616
sites = pd.read_csv(R / "contrast_by_site.csv").site.unique(); ok = set(sites); C = {s: dict(site=s) for s in sites}; bad = []
n = lambda block, e: len(native(block[e]["rows"]))
for f in glob.glob(W + "/audit_*.jsonl"):
    for r in map(json.loads, open(f, encoding="utf8")):
        if r["site"] not in ok or r["scheme"] != "light": continue
        c, v = C[r["site"]], {("d", 0): "ref", ("d", 1): "repeat", ("m", 0): "phone"}[r["view"], r["rep"]]
        c.update({f"{v}_{e}": n(r["load"], e) for e in ENG}, **{f"{v}_elements": r["census"]["dom"], f"{v}_text": r["census"]["text"]})
        if v == "ref": c.update({f"scrolled_{e}": n(r["scroll"], e) for e in ENG})
for f in glob.glob(PRE + "_*.jsonl"):
    for r in map(json.loads, open(f, encoding="utf8")):
        if r.get("err") or any("rows" not in x for x in r["load"].values()): bad.append((r["site"], r["rep"], r.get("err"))); continue
        C[r["site"]].update({f"new{r['rep']}_{e}": n(r["load"], e) for e in ENG}, **{f"new{r['rep']}_elements": r["census"]["dom"], f"new{r['rep']}_text": r["census"]["text"]})
T = pd.DataFrame(C.values()).sort_values("site"); T.to_csv(R / "site_counts.csv", index=False); T = T.set_index("site")
S = pd.read_csv(R / "sample.csv"); D = S[S.id.isin({s[:-2] for s in ok})].reset_index(drop=True); full = T.notna().all(axis=1); D = D[(D.id + "_a").map(full) & (D.id + "_b").map(full)].reset_index(drop=True)
code, u = pd.factorize(D.prompt); w = np.random.default_rng(SEED).multinomial(len(u), np.full(len(u), 1 / len(u)), size=B)[:, code].astype(float)
ci = lambda x: np.percentile(w @ np.asarray(x, float) / w.sum(1), [2.5, 97.5])
def dec(col, per=None):
    v = T[col] / T[per] if per else T[col]; return np.sign((D.id + "_b").map(v).values - (D.id + "_a").map(v).values)
rows = []
for e in ENG:
    for a, b in (("new0", "new1"), ("ref", "new0"), ("ref", "new1"), ("ref", "repeat")):
        x, y = dec(f"{a}_{e}"), dec(f"{b}_{e}"); rev = x * y == -1; k = int(rev.sum()); ex = binomtest(k, len(D)).proportion_ci(.95, "exact"); lo, hi = ci(rev); same = T[f"{a}_{e}"] == T[f"{b}_{e}"]
        rows.append(dict(engine=NAME[e], first=a, second=b, n=len(D), reversed=k, rate=k / len(D), lo=lo, hi=hi, exact_lo=ex.low, exact_hi=ex.high, changed=int((x != y).sum()), sites=int(full.sum()), sites_same_count=int(same[full].sum()), median_abs_change=float((T[f"{a}_{e}"] - T[f"{b}_{e}"]).abs()[full & ~same].median())))
pd.DataFrame(rows).to_csv(R / "reload_decisions.csv", index=False)
x0 = dec("ref_axe"); noise = dec("new0_axe") * dec("new1_axe") == -1; o = []        # the five protocol changes, with ordinary reload variation as the baseline
for lab, y in (("engine: axe-core to IBM", dec("ref_ibm")), ("engine: axe-core to HTML_CodeSniffer", dec("ref_hcs")), ("viewport: 1280 to 390 px", dec("phone_axe")), ("score: count to density", dec("ref_axe", "ref_elements")), ("state: load to scrolled", dec("scrolled_axe"))):
    rev = x0 * y == -1; a, b = int((rev & ~noise).sum()), int((noise & ~rev).sum()); lo, hi = ci(rev.astype(float) - noise)
    o.append(dict(contrast=lab, n=len(D), reversed=int(rev.sum()), reversed_by_reload=int(noise.sum()), excess=(rev.sum() - noise.sum()) / len(D), lo=lo, hi=hi, p=binomtest(a, a + b, .5).pvalue))
O = pd.DataFrame(o); O["p_holm"] = multipletests(O.p, method="holm")[1]; O.to_csv(R / "reload_excess.csv", index=False)
M = T[full]; ch = pd.DataFrame({c: (M[f"new0_{c}"] != M[f"new1_{c}"]) for c in ("text", "elements", *ENG)}); ch.mean().rename("share_of_sites_that_differ").to_csv(R / "reload_sites.csv")
main = pd.read_csv(R / "site_decisions.csv").set_index("contrast").reversed                                                       # recount must give the frozen numbers when no battle is lost
if len(D) == 820: assert [r["reversed"] for r in o] == [main[c] for c in ("engine: axe to IBM", "engine: axe to HTMLCS", "viewport: 1280 to 390 px", "score: count to density", "state: load to scrolled")]
pd.set_option("display.width", 250, "display.max_columns", 30); print("failed loads", len(bad), bad[:5], "battles", len(D)); [print(pd.read_csv(R / f).round(4).to_string()) for f in ("reload_decisions.csv", "reload_excess.csv", "reload_sites.csv")]
