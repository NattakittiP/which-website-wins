"""Write the battles' source files to a short, unsynced work folder. Usage: python 01_extract_sites.py <preference.parquet> <workdir> <battles.csv>
battles.csv needs a column `id`. Project build configs are never written: only our own Vite config runs."""
import sys, json, csv, pathlib, base64
import pyarrow.parquet as pq

SKIP = {"package.json", "package-lock.json"}
def safe(root, rel):
    p = (root / rel).resolve()
    return p if root.resolve() in p.parents else None      # untrusted paths may contain ..

def main(parquet, work, battles):
    want = {r["id"] for r in csv.DictReader(open(battles, encoding="utf8"))}
    out = pathlib.Path(work) / "sites"; n = 0
    for b in pq.ParquetFile(parquet).iter_batches(batch_size=256, columns=["id", "website_a", "website_b"]):
        for r in b.to_pylist():
            if r["id"] not in want: continue
            for s in "ab":
                w = json.loads(r["website_" + s]); d = w["files"]
                d = d if isinstance(d, dict) else {x["path"]: x["content"] for x in d}
                root = out / f"{r['id']}_{s}"; root.mkdir(parents=True, exist_ok=True)
                for rel, txt in d.items():
                    name = rel.rsplit("/", 1)[-1]
                    if "/" not in rel.strip("/") and (name in SKIP or "config." in name or name.startswith((".", "tsconfig"))): continue   # build settings live at the root
                    p = safe(root, rel)
                    if p and isinstance(txt, str): p.parent.mkdir(parents=True, exist_ok=True); p.write_text(txt, encoding="utf8")
                n += 1
    print("sites written", n)
if __name__ == "__main__": main(*sys.argv[1:4])
