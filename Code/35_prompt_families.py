"""Prompts that come from one fill-in template form a family (Jaccard overlap of three-word sequences >= .5, linked transitively). Writes prompt_families.csv, the strict held-out sample
(no family, user session or website source shared with a main or pilot battle) and the main results with families as bootstrap clusters. Run 34 (source) first. Reads no vote and no held-out outcome.
Usage: python 35_prompt_families.py <preference.parquet> <pilot.csv> <Results dir>"""
import sys, re, pathlib, numpy as np, pandas as pd, pyarrow.parquet as pq
from scipy.sparse import csr_matrix; from scipy.sparse.csgraph import connected_components
R = pathlib.Path(sys.argv[3]); M, H, P = pd.read_csv(R / "sample.csv"), pd.read_csv(R / "holdout_sample.csv"), pd.read_csv(sys.argv[2]); T, U = {}, {}
def text(p): return " ".join(map(text, p.values() if isinstance(p, dict) else p)) if isinstance(p, (dict, list)) else p if isinstance(p, str) else ""
def grams(t): w = t.split(); return set(zip(w, w[1:], w[2:])) or {t}
def families(ts):
    v = {}; X = [[v.setdefault(s, len(v)) for s in grams(t)] for t in ts]; n = np.array(list(map(len, X)))
    A = csr_matrix((np.ones(n.sum()), (np.repeat(np.arange(len(X)), n), np.concatenate(X))), shape=(len(X), len(v))); K = (A @ A.T).tocoo(); k = K.data / (n[K.row] + n[K.col] - K.data) >= .5
    return connected_components(csr_matrix((np.ones(k.sum()), (K.row[k], K.col[k])), shape=(len(X),) * 2), directed=False)[1]
f = families(["make a blue shop page for tom", "make a blue shop page for ann", "a poem about rain and wind"]); assert f[0] == f[1] != f[2]
for b in pq.ParquetFile(sys.argv[1]).iter_batches(batch_size=1024, columns=["id", "prompt", "session_id"]):
    for r in b.to_pylist(): T[r["id"]] = " ".join(re.findall(r"\w+", text(r["prompt"]).lower())); U[r["id"]] = r["session_id"]
A = pd.concat([d[["id"]].assign(sample=s) for s, d in (("main", M), ("held-out", H), ("pilot", P))], ignore_index=True); A["family"] = families([T[i] for i in A.id]); A["session"] = A.id.map(U); A[["id", "sample", "family"]].to_csv(R / "prompt_families.csv", index=False)
known = A[A["sample"] != "held-out"]; h = A[A["sample"] == "held-out"].set_index("id"); same = {s[:-2] for s in pd.read_csv(R / "leakage_same_source.csv").held_out_site}
why = pd.DataFrame({"prompt family": h.family.isin(known.family), "user session": h.session.isin(known.session), "website source": h.index.isin(same)}, index=h.index); X = H[~H.id.map(why.any(axis=1))]; assert not X.prompt_in_main.any(); X.to_csv(R / "holdout_strict.csv", index=False)
print("held-out", len(H), "| shared:", why.sum().to_dict(), "| strict", len(X), "battles,", X.prompt.nunique(), "prompts,", h.loc[X.id].family.nunique(), "families"); m = A[A["sample"] == "main"].set_index("id").family; print("main", len(m), "battles,", M.prompt.nunique(), "prompts,", m.nunique(), "families, largest", m.value_counts().head(6).tolist())
# main results again, prompts against families as the resampled unit
C = pd.read_csv(R / "site_counts.csv").set_index("site"); D = M[(M.id + "_a").isin(C.index)].reset_index(drop=True); I = pd.read_csv(R / "census_elements.csv", low_memory=False, usecols=["site", "below", "flagged", "ibm_s", "ibm_r", "hcs_s", "hcs_r"]); I = I[I.flagged]
import json; bad = {s[:-2] for s in json.load(open(R / "census_flow.json"))["site_errors"]}; Q = D[~D.id.isin(bad)].reset_index(drop=True)
def dec(v, d): return np.sign((d.id + "_b").map(v).fillna(0).values - (d.id + "_a").map(v).fillna(0).values)
def ci(x, unit): c, u = pd.factorize(unit); w = np.random.default_rng(20270616).multinomial(len(u), np.full(len(u), 1 / len(u)), size=2000)[:, c].astype(float); return np.percentile((w @ x) / w.sum(1), [2.5, 97.5])
n = lambda mask: I[mask].groupby("site").size(); ref, y = dec(C.ref_axe, D), dec(n(I.below), Q); out = []
for lab, v in (("engine: IBM", C.ref_ibm), ("engine: HTML_CodeSniffer", C.ref_hcs), ("score: density", 100 * C.ref_axe / C.ref_elements), ("viewport: 390 px", C.phone_axe), ("state: scrolled", C.scrolled_axe)):
    x = (ref * dec(v, D) == -1).astype(float); out.append(dict(result="reversed, " + lab, n=len(D), count=int(x.sum()), value=x.mean(), d=D, x=x))
for e in ("ibm", "hcs"): a, b = (dec(n(I[f"{e}_{k}"]), Q) * y == -1 for k in "sr"); x = a.astype(float) - b; out.append(dict(result=f"drop of choices opposite to the pixels, {e}", n=len(Q), count=int(a.sum()) - int(b.sum()), value=x.mean(), d=Q, x=x))
for o in out: d, x = o.pop("d"), o.pop("x"); (o["prompt_lo"], o["prompt_hi"]), (o["family_lo"], o["family_hi"]) = ci(x, d.prompt), ci(x, d.id.map(m))
print(pd.DataFrame(out).round(4).to_string()); pd.DataFrame(out).to_csv(R / "robust_prompt_families.csv", index=False)
