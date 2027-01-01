"""Reversal rate of each engine pair on the shared checks, as shipped and as rgb, with its own interval (Fig. 1b). 30_full_analyse.py stores only the interval of the change.
Same rule mapping, battles, prompt bootstrap and seed as 30_full_analyse.py; stops if a count or an interval of the change differs from the stored ladder.
Usage: python 48_shared_rates.py <holdout records .jsonl.gz> <sample csv> <resultsdir>"""
import sys, json, gzip, itertools, pathlib, numpy as np, pandas as pd
from rules import shared
THREE, R = ("axe", "ibm", "hcs"), pathlib.Path(sys.argv[3]); site = {}
for l in gzip.open(sys.argv[1], "rt", encoding="utf8"):
    r = json.loads(l)
    if r.get("err") or any("rows" not in r[k][e] for k in ("load", "scroll", "rgb") if k in r for e in THREE) or r["census"]["text"] == 0: site.pop(r["site"], None); continue
    m = site[r["site"]] = {}
    for e in THREE:
        a, b = (shared(e, r[k][e]["rows"]) for k in ("scroll", "rgb")); m[e, "as shipped"] = len(a); m[e, "as rgb"] = len({x for x in a if x[0] != "contrast"} | {x for x in b if x[0] == "contrast"})
D = pd.read_csv(sys.argv[2]); D = D[[f"{i}_a" in site and f"{i}_b" in site for i in D.id] & ~D.prompt_in_main.values].reset_index(drop=True); n = len(D)
c, u = pd.factorize(D.prompt); w = np.random.default_rng(20270616).multinomial(len(u), np.full(len(u), 1 / len(u)), size=2000)[:, c].astype(float)
def ci(v): return (v.mean(), *np.nanpercentile((w @ v) / w.sum(1), [2.5, 97.5]))
def side(k): return np.array([np.sign(site[f"{i}_b"][k] - site[f"{i}_a"][k]) for i in D.id])
L = pd.read_csv(R / "full_holdout_ladder.csv"); L = L[L.kind.isna() & (L.battles == "new prompts")].set_index(["first", "second"]); out = []
for e, f in itertools.combinations(THREE, 2):
    v = [(side((e, arm)) * side((f, arm)) == -1).astype(float) for arm in ("as shipped", "as rgb")]; q = L.loc[(e, f)]
    assert (n, v[0].sum(), v[1].sum()) == (q.n, q.before, q.after) and np.allclose(ci(v[1] - v[0]), (q.change, q.lo, q.hi)), (e, f)
    out += [dict(battles="new prompts", first=e, second=f, colours=arm, n=n, reversed=int(x.sum()), **dict(zip(("rate", "lo", "hi"), ci(x)))) for arm, x in zip(("as shipped", "as rgb"), v)]
t = pd.DataFrame(out); t.to_csv(R / "full_holdout_shared_rates.csv", index=False); print(t.to_string())
