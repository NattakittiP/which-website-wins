"""Freeze the main sample. Usage: python 00_sample.py <preference.parquet> <build-package.json> <pilot.csv> <out.csv>. Never reads the vote column."""
import sys, json, hashlib, pandas as pd, pyarrow.parquet as pq
K = 24
have = set(json.load(open(sys.argv[2], encoding="utf8"))["dependencies"]); pilot = set(pd.read_csv(sys.argv[3]).id); rows = []
def deps(w):
    d = json.loads(w)["files"]; d = d if isinstance(d, dict) else {x["path"]: x["content"] for x in d}
    return set(json.loads(next(v for k, v in d.items() if k.strip("/") == "package.json")).get("dependencies", {}))
for b in pq.ParquetFile(sys.argv[1]).iter_batches(batch_size=256, columns=["id", "category", "prompt", "model_a", "model_b", "website_a", "website_b"]):
    for r in b.to_pylist():
        rows.append(dict(id=r["id"], category=r["category"], model_a=r["model_a"], model_b=r["model_b"], prompt=hashlib.sha256(json.dumps(r["prompt"], sort_keys=True, default=str).encode()).hexdigest()[:16],
                         deps=deps(r["website_a"]) | deps(r["website_b"]) <= have))
D = pd.DataFrame(rows); flow = [("all battles", len(D))]
for name, keep in [("document-type categories (no gaming, simulations)", lambda d: ~d.category.isin(["gaming", "simulations"])),
                   ("both models publicly named", lambda d: ~d.model_a.str.startswith("private") & ~d.model_b.str.startswith("private")),
                   ("two different models", lambda d: d.model_a != d.model_b), ("dependencies inside the pinned set", lambda d: d.deps), ("not used in the pilot", lambda d: ~d.id.isin(pilot))]:
    D = D[keep(D)]; flow.append((name, len(D)))
top = set(pd.concat([D.model_a, D.model_b]).value_counts().sort_index().sort_values(ascending=False, kind="stable").index[:K])
D = D[D.model_a.isin(top) & D.model_b.isin(top)]; flow.append((f"both models among the {K} most frequent", len(D)))
D.drop(columns="deps").sort_values("id").to_csv(sys.argv[4], index=False); pd.DataFrame(flow, columns=["step", "battles"]).to_csv(sys.argv[4].replace(".csv", "_flow.csv"), index=False)
n = pd.concat([D.model_a, D.model_b]).value_counts(); print(pd.DataFrame(flow).to_string()); print("prompts", D.prompt.nunique(), "sites per model", n.min(), n.median(), n.max()); print(n.to_string())
