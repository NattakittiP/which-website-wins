"""Which toolchain the generated projects declare, and whether the models wrote the unreadable colours themselves. Usage: python 22_stack_versions.py <preference.parquet> <results dir>
Reads the published source files, never the vote column. Writes stack_by_site.csv and stack_summary.csv."""
import sys, json, re, hashlib, pathlib, pandas as pd, pyarrow.parquet as pq
R = pathlib.Path(sys.argv[2]); N = pd.read_csv(R / "colour_syntax_by_site.csv")[["site", "text", "nonrgb"]]; ok = set(N.site); want = {s[:-2] for s in ok}; rows = []
MODERN = re.compile(r"\b(oklch|oklab|lab|lch|color|color-mix)\(", re.I); CLASS = re.compile(r"\b(?:text|bg|from|via|to|border)-(?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-\d{2,3}\b")
for b in pq.ParquetFile(sys.argv[1]).iter_batches(batch_size=256, columns=["id", "website_a", "website_b"]):
    for r in b.to_pylist():
        if r["id"] not in want: continue
        for s in "ab":
            k = f"{r['id']}_{s}"; d = json.loads(r["website_" + s])["files"]; d = {p.strip("/"): t for p, t in (d.items() if isinstance(d, dict) else ((x["path"], x["content"]) for x in d))}
            if k not in ok: continue
            pk = json.loads(d["package.json"]); dep = {**pk.get("dependencies", {}), **pk.get("devDependencies", {})}; css = d.get("src/index.css") or ""; src = "\n".join(t for p, t in sorted(d.items()) if p.startswith("src") and isinstance(t, str))
            rows.append(dict(site=k, tailwindcss=dep.get("tailwindcss"), tailwind_vite=dep.get("@tailwindcss/vite"), vite=dep.get("vite"), react=dep.get("react"), imports_tailwind4=bool(re.search(r"@import\s+[\"']tailwindcss", css)), v3_directives="@tailwind " in css,
                             writes_oklch="oklch(" in src, writes_modern_colour=bool(MODERN.search(src)), palette_classes=len(CLASS.findall(src)), source=hashlib.md5(src.encode()).hexdigest()))
T = pd.DataFrame(rows).merge(N, on="site"); assert len(T) == len(ok); T["same_source_as_other"] = T.source.duplicated(keep=False); T.drop(columns="source").sort_values("site").to_csv(R / "stack_by_site.csv", index=False)
o = [dict(item=c, value=v, sites=n) for c in ("tailwindcss", "tailwind_vite", "vite", "react", "imports_tailwind4", "v3_directives", "writes_oklch", "writes_modern_colour", "same_source_as_other") for v, n in T[c].value_counts(dropna=False).items()]
o += [dict(item=f"text outside rgb, imports_tailwind4={v}", value=f"{g.nonrgb.sum()} of {g.text.sum()} elements", sites=len(g)) for v, g in T.groupby("imports_tailwind4")] + [dict(item="uses Tailwind palette classes", value=v, sites=n) for v, n in (T.palette_classes > 0).value_counts().items()]
o += [dict(item="text outside rgb but no oklch in the source", value=f"{T[(T.nonrgb > 0) & ~T.writes_oklch].nonrgb.sum()} of {T.nonrgb.sum()} elements", sites=int(((T.nonrgb > 0) & ~T.writes_oklch).sum()))]
pd.DataFrame(o).to_csv(R / "stack_summary.csv", index=False); print(pd.DataFrame(o).to_string())
