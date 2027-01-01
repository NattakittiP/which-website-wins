"""Exploratory checks chosen after the main results were seen. Usage: python 09_posthoc.py <workdir> <sample.csv> <resultsdir>"""
import sys, json, glob, collections, pandas as pd, numpy as np
from scipy.stats import spearmanr
from rules import shared, native, MAP
W, SAMPLE, R = sys.argv[1:4]; D = pd.read_csv(SAMPLE); model = {f"{r.id}_{s}": getattr(r, "model_" + s) for r in D.itertuples() for s in "ab"}
keep = set(pd.read_csv(R + "/contrast_by_site.csv").site); cross, seen, cnt, usable, sil = collections.Counter(), [], {}, set(), collections.Counter()
for f in glob.glob(W + "/audit_*.jsonl"):
    for r in map(json.loads, open(f, encoding="utf8")):
        k = (r["view"], r["scheme"], r["rep"]); s = r["site"]
        if r["census"]["text"] and all("rows" in r.get(b, {}).get(e, {}) for b in (("load",) if r["rep"] else ("load", "scroll", "rgb")) for e in ("axe", "ibm")): usable.add((s, *k))
        if k != ("d", "light", 0): continue
        if "rows" in r["load"]["ibm"]: cnt[s] = [len(native(r["load"][e]["rows"])) for e in ("axe", "ibm")]
        if s not in keep: continue
        row = dict(site=s, model=model[s], text=r["census_s"]["text"], nonrgb=sum(v for q, v in r["census_s"]["syn"].items() if q != "rgb|rgb"))
        for arm in ("scroll", "rgb"):
            o = {}                                          # element -> axe outcome for contrast
            for rule, out, u, tag in r[arm]["axe"]["rows"]:
                if rule == "color-contrast": o[u] = out
            for e in ("axe", "ibm", "hcs"):
                fl = {u for c, u in shared(e, r[arm][e]["rows"]) if c == "contrast"}; row[f"{e}_{arm}"] = len(fl)
                if e != "axe":
                    for u in fl: cross[(arm, e, o.get(u, "none"))] += 1
            ie = {x[2] for x in r[arm]["ibm"]["rows"] if MAP["ibm"](x[0], x[3]) == "contrast"}; hs = {x[2] for x in r[arm]["hcs"]["rows"] if "1_4_3" in x[0]}
            for u, out in o.items(): sil[(arm, "axe " + out)] += 1; sil[(arm, "axe " + out, "ibm silent")] += u not in ie; sil[(arm, "axe " + out, "hcs silent")] += u not in hs
        seen.append(row)
M = pd.DataFrame(seen); M.groupby("model").agg(sites=("site", "size"), **{c: (c, "sum") for c in M.columns[2:]}).assign(share_nonrgb=lambda d: d.nonrgb / d.text, ibm_seen=lambda d: d.ibm_scroll / d.ibm_rgb, hcs_seen=lambda d: d.hcs_scroll / d.hcs_rgb).to_csv(R + "/posthoc_by_model.csv")
g = pd.read_csv(R + "/posthoc_by_model.csv"); print(g[["model", "share_nonrgb", "axe_scroll", "ibm_seen", "hcs_seen"]].sort_values("share_nonrgb").to_string()); print("spearman share vs seen", spearmanr(g.share_nonrgb, g.ibm_seen), spearmanr(g.share_nonrgb, g.hcs_seen))
pd.DataFrame([dict(arm=a, engine=e, axe_outcome=o, elements=v) for (a, e, o), v in sorted(cross.items())]).to_csv(R + "/posthoc_axe_outcome_of_failures.csv", index=False); print(sorted(cross.items()))
pd.DataFrame([dict(key=" | ".join(k), elements=v) for k, v in sorted(sil.items())]).to_csv(R + "/posthoc_silent_elements.csv", index=False); print(sorted(sil.items()))
need = [("d", "light", 0), ("m", "light", 0), ("d", "light", 1)]; ok = [b for b in D.id if all((f"{b}_{s}", *q) in usable for s in "ab" for q in need)]
d = np.array([[cnt[b + "_b"][i] - cnt[b + "_a"][i] for i in (0, 1)] for b in ok]); rev = d[:, 0] * d[:, 1] < 0; print("axe to IBM without requiring HTML_CodeSniffer:", len(ok), int(rev.sum()), rev.mean())
m = np.abs(d[:, 0]); T = []                                 # reversal by size of the reference margin, valid battles only
V = [b for b in ok if b + "_a" in keep]; ix = [ok.index(b) for b in V]
for lo, hi in ((1, 1), (2, 4), (5, 9), (10, 19), (20, 10**9)): q = [i for i in ix if lo <= m[i] <= hi]; T.append(dict(margin=f"{lo}-{hi}" if hi < 10**9 else f"{lo}+", battles=len(q), reversed_ibm=int(rev[q].sum()), rate=rev[q].mean()))
pd.DataFrame(T).to_csv(R + "/posthoc_margin.csv", index=False); print(pd.DataFrame(T))
one = D[D.id.isin(V)].drop_duplicates("prompt").id; j = [ok.index(b) for b in one]; print("one battle per prompt:", len(j), rev[j].mean())
