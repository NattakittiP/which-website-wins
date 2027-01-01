"""Why the pixels support only half of what QualWeb fails (exploratory, after the results were known).
python 50_qualweb_unsupported.py sample  <results> <out.csv> <trace input.jsonl>  draws text elements that QualWeb 0.8.6 fails, seed 20270616
python 50_qualweb_unsupported.py analyse <results> <sample.csv> <trace.jsonl>          needs the output of 49_qualweb_trace.cjs
python 50_qualweb_unsupported.py known   <results> <trace of 49_qualweb_known.html>    checks both calculations on a page with known answers"""
import gzip, json, sys
import numpy as np, pandas as pd
R, N = sys.argv[2], {"above": 200, "below": 100}
E = pd.read_csv(f"{R}/full_holdout_elements.csv.gz", low_memory=False)
F = E[(E.said.str[8] == "F") & E.measured & ~E.disabled].copy(); F["group"] = np.where(F.below, "below", "above")
if sys.argv[1] == "sample":
    g = np.random.default_rng(20270616)
    s = pd.concat([F[F.group == k].iloc[np.sort(g.permutation((F.group == k).sum())[:n])] for k, n in N.items()])
    s[["site", "uid", "group", "ratio", "thr", "px", "bold"]].to_csv(sys.argv[3], index=False)
    want = s.groupby("site").uid.apply(list).to_dict()
    with open(sys.argv[4], "w", encoding="utf8") as f:
        for l in gzip.open(f"{R}/raw/full_holdout_records.jsonl.gz", "rt", encoding="utf8"):
            if (r := json.loads(l))["site"] in want:                       # place of every element in the stored report of QualWeb
                q = [x for x in r["qw"]["rows"] if x[0] == "QW-ACT-R37"]; at = {x[2]: i for i, x in enumerate(q) if x[1] == "F"}
                f.write(json.dumps(dict(site=r["site"], want=[(u, at[u]) for u in want[r["site"]]], said="".join(x[1] for x in q))) + "\n")
    print(F.group.value_counts().to_dict(), len(s), s.site.nunique()); sys.exit()
WHITE = [255, 255, 255]
over = lambda c, a, b: [a * x + (1 - a) * y for x, y in zip(c, b)]
def lum(c): return sum(k * (v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4) for k, v in zip((.2126, .7152, .0722), (x / 255 for x in c)))
def ratio(a, b): a, b = sorted((lum(a), lum(b))); return (b + .05) / (a + .05)
assert abs(ratio([0] * 3, WHITE) - 21) < 1e-9 and over([0] * 3, .5, WHITE) == [127.5] * 3
def as_rule(i):
    """what QW-ACT-R37 computes: the first background that is not fully transparent, laid over white"""
    L = i["layers"]; base = WHITE if not L or "image" in L[0] else [round(x) for x in over(L[0]["color"][:3], L[0]["color"][3] * L[0]["opacity"], WHITE)]
    return ratio(over(i["fg"][:3], i["fg"][3] * i["opacity"], base), base)
def layered(i):
    """the same text over all backgrounds of its ancestors, down to the first opaque one or the white page"""
    if any("image" in l for l in i["layers"]): return np.nan
    base = WHITE
    for l in reversed(i["layers"]): base = over(l["color"][:3], l["color"][3], base)
    return ratio(over(i["fg"][:3], i["fg"][3] * i["opacityAll"], base), base)
def kind(i):
    L = i["layers"]
    if i["code"] == "F2": return "gradient on the element itself"
    if not L or "image" in L[0]: return "no background colour found"
    return "first background is see-through" if L[0]["color"][3] * L[0]["opacity"] < 1 else "first background is opaque"
if sys.argv[1] == "known":                                                 # page whose labels state what the screen shows
    K = pd.DataFrame([dict(text=i["text"], qualweb=i["outcome"], as_rule=as_rule(i), layered=layered(i)) for i in json.loads(open(sys.argv[3], encoding="utf8").readline())["items"]])
    assert ((K.as_rule + .02 >= 4.5) == (K.qualweb == "P")).all() and ((K.layered >= 4.5) == K.text.str.startswith("pass")).all(); K.to_csv(f"{R}/qualweb_known_answers.csv", index=False); print(K.round(4).to_string()); sys.exit()
S, T = pd.read_csv(sys.argv[3]), [json.loads(l) for l in open(sys.argv[4], encoding="utf8")]
rows = [dict(site=r["site"], uid=i["uid"], outcome=i["outcome"], now_px=i["px"], kind=kind(i), stop=i["stop"], placed=i["placed"], alpha=i["layers"][0]["color"][3] if i["layers"] and "color" in i["layers"][0] else np.nan, as_rule=as_rule(i), layered=layered(i)) for r in T for i in r.get("items", [])]
D = S.merge(pd.DataFrame(rows), on=["site", "uid"], how="left"); D["used"] = (D.outcome == "F") & (D.px == D.now_px)
D["rule_repeated"] = D.as_rule + .02 < D.thr; D["passes_layered"] = D.layered >= D.thr; D.to_csv(f"{R}/qualweb_sample_traced.csv", index=False)
def wilson(k, n, z=1.959963984540054): p = k / n; c, h, d = p + z * z / 2 / n, z * (p * (1 - p) / n + z * z / 4 / n / n) ** .5, 1 + z * z / n; return (c - h) / d, (c + h) / d
assert [round(x, 4) for x in wilson(7, 10)] == [.3968, .8922]
out = []
for g, d in D.groupby("group"):
    u = d[d.used]; out.append((g, "sampled", len(d), len(d), "", "")); out.append((g, "traced again, still failed by QualWeb", len(u), len(d), "", ""))
    for what, k in [(x, int((u.kind == x).sum())) for x in sorted(set(D.kind.dropna()))] + [("see-through over a picture or gradient", int(((u.kind == "first background is see-through") & u.layered.isna()).sum())), ("rule's own result repeated by hand, solid backgrounds only", int(u[u.kind != "gradient on the element itself"].rule_repeated.sum())), ("all layers known", int(u.layered.notna().sum())), ("all layers known and enough contrast over them", int(u.passes_layered.sum()))]: out.append((g, what, k, len(u), *wilson(k, len(u))))
out = pd.DataFrame(out, columns="group what k n low high".split()); out["share"] = out.k / out.n; out.to_csv(f"{R}/qualweb_sample_summary.csv", index=False); print(out.to_string())
print(D[D.used].groupby(["group", "kind", "stop"]).agg(n=("uid", "size"), pixels=("ratio", "median"), rule=("as_rule", "median"), layered=("layered", "median"), alpha=("alpha", "median"), placed=("placed", "sum")).to_string())
