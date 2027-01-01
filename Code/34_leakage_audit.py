"""Overlap between pilot, main and held-out samples: battles, user sessions, prompts (exact and near), source code, models, earlier records. Reads no outcome and no vote.
Usage: python 34_leakage_audit.py <preference.parquet> <pilot.csv> <Results dir> prompts|source|records. Each part writes leakage_audit_<part>.csv; prompts also writes leakage_near_prompts.csv, source leakage_same_source.csv."""
import sys, re, json, gzip, glob, hashlib, pathlib, numpy as np, pandas as pd, pyarrow as pa, pyarrow.compute as pc, pyarrow.parquet as pq
from scipy.sparse import csr_matrix
R, PART = pathlib.Path(sys.argv[3]), sys.argv[4]; M, H, P = pd.read_csv(R / "sample.csv"), pd.read_csv(R / "holdout_sample.csv"), pd.read_csv(sys.argv[2]); out = []
def add(check, n, of="", note=""): out.append(dict(check=check, n=n, of=of, note=note)); print(f"{check}: {n}{' of ' + str(of) if of != '' else ''} {note}", flush=True)
sm, sh, sp = set(M.id), set(H.id), set(P.id); new = set(H[~H.prompt_in_main].id); want = pa.array(sorted(sm | sh | sp))
def rows(cols):
    for b in pq.ParquetFile(sys.argv[1]).iter_batches(batch_size=128, columns=["id", *cols]): yield from b.filter(pc.is_in(b["id"], value_set=want)).to_pylist()
if PART == "prompts":
    add("battles in main and held-out", len(sm & sh)); add("pilot battles in main", len(sp & sm)); add("pilot battles in held-out", len(sp & sh))
    def text(p): return " ".join(map(text, p.values() if isinstance(p, dict) else p)) if isinstance(p, (dict, list)) else p if isinstance(p, str) else ""   # every string, whatever the nesting
    T, S = {}, {}
    for r in rows(["prompt", "session_id"]): T[r["id"]] = " ".join(re.findall(r"\w+", text(r["prompt"]).lower())); S[r["id"]] = r["session_id"]
    key = lambda D, ids: {D[i] for i in ids}
    for lab, D in (("prompt, without case and punctuation,", T), ("user session", S)):
        km = key(D, sm); add(f"new-prompt held-out battles that share the {lab} with a main battle", sum(D[i] in km for i in new), len(new))
        kp = key(D, sp); add(f"new-prompt held-out battles that share the {lab} with a pilot battle", sum(D[i] in kp for i in new), len(new)); add(f"main battles that share the {lab} with a pilot battle", sum(D[i] in kp for i in sm), len(sm))
    def near(a, b):                                           # best Jaccard overlap of three-word sequences of each text in a with any text in b
        sg = lambda t: set(zip(w := t.split(), w[1:], w[2:])) or {t}; v = {}; X = [[{v.setdefault(s, len(v)) for s in sg(t)} for t in ts] for ts in (a, b)]
        A, B = (csr_matrix((np.ones(sum(map(len, x))), (np.repeat(range(len(x)), list(map(len, x))), [k for s in x for k in s])), shape=(len(x), len(v))) for x in X); k = (A @ B.T).toarray(); j = k / (np.asarray(A.sum(1)) + np.asarray(B.sum(1)).T - k); return j.max(1), j.argmax(1)
    assert near(["build a blue shop page"], ["other text here now", "build a blue shop page"])[0][0] == 1
    a, b = sorted(new), sorted(sm); s, w = near([T[i] for i in a], [T[i] for i in b])
    for t in (.9, .8, .5): add(f"new-prompt held-out battles with a main prompt of overlap at least {t}", int((s >= t).sum()), len(a), "Jaccard, three-word sequences")
    pd.DataFrame(dict(id=a, overlap=s, main_id=[b[i] for i in w])).query("overlap >= .5").sort_values("overlap", ascending=False).to_csv(R / "leakage_near_prompts.csv", index=False)
    mod = set(M.model_a) | set(M.model_b); k = H.model_a.isin(mod).astype(int) + H.model_b.isin(mod)
    for n in (0, 1, 2): add(f"held-out battles with {n} models of the main sample", int((k == n).sum()), len(H))
if PART == "source":
    def src(w):
        d = json.loads(w)["files"]; d = d if isinstance(d, dict) else {x["path"]: x["content"] for x in d}
        return hashlib.sha256(json.dumps(sorted((k, "".join(v.split())) for k, v in d.items() if isinstance(v, str) and k.strip("/").startswith("src"))).encode()).hexdigest()
    C = {r["id"]: (src(r["website_a"]), src(r["website_b"])) for r in rows(["website_a", "website_b"])}
    for lab, ids in (("main", sm), ("pilot", sp)): c = {h for i in ids for h in C[i]}; add(f"held-out websites with the same source code as a {lab} website", sum(h in c for i in sh for h in C[i]), 2 * len(sh), "files under src, white space ignored"); add(f"new-prompt held-out battles with such a website ({lab})", sum(any(h in c for h in C[i]) for i in new), len(new))
    twin = {h for i in sm for h in C[i]}; dup = [(f"{i}_{x}", h) for i in sorted(sh) for x, h in zip("ab", C[i]) if h in twin]; back = {}
    for i in sorted(sm): [back.setdefault(h, []).append(f"{i}_{x}") for x, h in zip("ab", C[i])]
    pd.DataFrame([(s, h[:12], len(back[h]), back[h][0], s[:-2] in new) for s, h in dup], columns=["held_out_site", "source", "main_sites", "first_main_site", "new_prompt"]).to_csv(R / "leakage_same_source.csv", index=False)
if PART == "records":                                         # any earlier measurement of a held-out website
    for f in sorted(glob.glob(str(R / "raw" / "*.jsonl.gz"))):
        if "full_holdout" in f: continue
        with gzip.open(f, "rt", encoding="utf8") as z: ids = {m for l in z for m in re.findall(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", l[:300])}
        add(f"held-out battles in {pathlib.Path(f).name}", len(ids & sh), len(ids), "battles in the file")
pd.DataFrame(out).to_csv(R / f"leakage_audit_{PART}.csv", index=False)
