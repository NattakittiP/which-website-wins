"""Exploratory checks of the pixel reference, made after all results were known (1 January 2027). No website is measured; everything comes from the packed records.
1. other readings of low-contrast text  2. battles in which number and share of low-contrast text agree  3. reversals by share of text coloured outside rgb()  4. spread of the contrast inside an element  5. repeated answers of the raters
Usage: python 59_scope_checks.py <records .jsonl.gz> <sample csv> <main|holdout> <outdir> [census_sites.csv]
Loading, rule mapping and bootstrap are the lines of the locked 30_full_analyse.py, run unchanged except for the file it writes and an import that they do not need."""
import sys, pathlib
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); src = (HERE / "30_full_analyse.py").read_text(encoding="utf-8")
def cut(text, old, new): assert text.count(old) == 1, old; return text.replace(old, new)
load, rest = src.split("# references: number of failing text elements per website\n"); load = cut(load, "from statsmodels.stats.multitest import multipletests\n", ""); load = cut(load, '; E.to_csv(OUT / f"full_{SET}_elements.csv.gz", index=False)', "")
exec(load + "\n".join(l for l in rest.split("\n") if l.startswith("def per(")) + "\n" + rest[rest.index("class Sub:"):rest.index("rev, lad, bat, chg, tests")])
import csv, glob, collections
for k in ("p05", "p95", "px"): E[k] = pd.to_numeric(E[k], errors="coerce")
name = "new prompts" if SET == "holdout" else "all text not measured before"; q = Sub(subs[name].reset_index(drop=True)); save = lambda rows, f: pd.DataFrame(rows).to_csv(OUT / f"scope_{SET}_{f}.csv", index=False); M = E.measured & ~E.disabled; out = lambda k: E.said.str[ARMS.index(k + ", as shipped")]
T3 = [out(e) for e in THREE]; fails = np.logical_or.reduce([x == "F" for x in T3]); named = np.logical_or.reduce([x.isin(["F", "U"]) for x in T3]); deco = E.ariaHidden | E.pictograph
READ = {"fixed reference": E.below, "without text hidden from assistive technology and pictographs": E.below & ~deco, "also without text of 72 px and more": E.below & ~deco & (E.px < 72), "only text that one of the three engines fails or sends to review": E.below & named,
        "both: only such text, without hidden text and pictographs": E.below & named & ~deco, "worst pixels (5th percentile) below the limit": M & (E.p05 < E.thr), "even the best pixels (95th percentile) below the limit": M & (E.p95 < E.thr), "ratio below 3 for text of any size": E.below & (E.ratio < 3)}
pr = pd.concat([D.set_index("a").prompt, D.set_index("b").prompt]); code, up = pd.factorize(pr); g = E.site.map(pd.Series(code, index=pr.index)).values; W = np.vstack([np.ones(len(up)), np.random.default_rng(SEED).multinomial(len(up), np.full(len(up), 1 / len(up)), size=B)])
def share(a, b): v = W @ np.bincount(g[np.asarray(a)], minlength=len(up)) / (W @ np.bincount(g[np.asarray(b)], minlength=len(up))); return dict(share=v[0], lo=np.percentile(v[1:], 2.5), hi=np.percentile(v[1:], 97.5))
ref, el, ROWS = [], [], lambda x1, x2: {c + k: v for c, f in (("opposite_", lambda x, y: x * y == -1), ("same_", lambda x, y: x == y)) for k, v in ((k, v) for k, v in q.change(f(x1, Y), f(x2, Y)).items() if k in ("before", "after", "change", "lo", "hi"))}
for lab, m in READ.items():
    Y = q.dec(per(m)); ref += [dict(battles=name, n=q.n, reference=lab, engine=e, **ROWS(q.dec(f"{e}, as shipped"), q.dec(f"{e}, as rgb"))) for e in THREE]
    el += [dict(reference=lab, elements=int(m.sum()), what=w, k=int((m & z).sum()), **share(m & z, m)) for w, z in [(f"failed by {e} as shipped", out(e) == "F") for e in ("axe", "ibm", "hcs", "qualweb")] + [("failed by none of the three", ~fails), ("neither failed nor sent to review by the three", ~named), ("not failed, sent to review by at least one of the three", ~fails & named)]]
save(ref, "references"); save(el, "elements")
n = per(E.below); a, b = q.dec(n), q.dec(n / S.text.clip(lower=1)); both = (a == b) & (a != 0); rows = []
for e in THREE:
    x, y = (q.dec(f"{e}, {k}") * a == -1 for k in ("as shipped", "as rgb")); v = q.ci(((y & both).astype(float) - (x & both)), both); rows.append(dict(battles=name, n=q.n, same_winner=int(both.sum()), other_winner=int((a * b == -1).sum()), engine=e, opposite_before=int((x & both).sum()), opposite_after=int((y & both).sum()), change=v[0], lo=v[1], hi=v[2]))
save(rows, "number_and_share")
col = {}
for r in records():
    if r["site"] in S.index and not r.get("err"): c = [i.get("color") or "" for i in r["items"]]; col[r["site"]] = sum(not x.startswith("rgb") for x in c) / max(1, len(c))
z = np.maximum(q.d.a.map(col), q.d.b.map(col)).values; assert not np.isnan(z).any(); rows = []
for lab, m in (("none", z == 0), ("less than half", (z > 0) & (z < .5)), ("half or more", z >= .5)):
    for e, f in itertools.combinations(THREE, 2): x, y = (q.dec(f"shared {e}, {k}") * q.dec(f"shared {f}, {k}") == -1 for k in ("as shipped", "as rgb")); v = q.ci((y & m).astype(float) - (x & m), m); rows.append(dict(battles=name, text_outside_rgb=lab, n=int(m.sum()), first=e, second=f, before=int((x & m).sum()), after=int((y & m).sum()), change=v[0], lo=v[1], hi=v[2]))
save(rows, "colour_share")
save([dict(what=w, k=int(k), n=int(m), share=k / m) for w, k, m in (("5th and 95th percentile on different sides of the limit", (E.measured & (E.p05 < E.thr) & (E.p95 >= E.thr)).sum(), E.measured.sum()), ("below the limit on a disabled control, left out", ((E.ratio < E.thr) & E.disabled).sum(), (E.ratio < E.thr).sum()),
      ("low-contrast text hidden from assistive technology", (E.below & E.ariaHidden).sum(), E.below.sum()), ("low-contrast pictographs", (E.below & E.pictograph).sum(), E.below.sum()), ("low-contrast text of 72 px and more", (E.below & (E.px >= 72)).sum(), E.below.sum()))], "pixel_spread")
if SET == "main":                                             # the 100 texts of the check by people come from the main sample
    K = {r["id"]: r for r in csv.DictReader(open(OUT / "human_key.csv", encoding="utf-8-sig"))}; C = collections.defaultdict(lambda: [0, 0])
    for f in sorted(glob.glob(str(HERE.parent / "Human_Check/answers/human_R?.csv"))):
        two = collections.defaultdict(list); [two[r["id"]].append(r["answer"]) for r in csv.DictReader(open(f, encoding="utf-8-sig")) if r["part"] == "pair"]
        for i, v in two.items():
            if len(v) == 2: t = float(K[i]["ratio"]) / float(K[i]["thr"]); t = max(t, 1 / t); k = "factor 1 to 1.25" if t < 1.25 else "factor 1.25 to 1.5" if t < 1.5 else "factor 1.5 and more"; C[k][0] += v[0] == v[1]; C[k][1] += 1
    pd.DataFrame([dict(distance_from_the_limit=k, same_answer=C[k][0], repeats=C[k][1]) for k in sorted(C)]).to_csv(OUT / "human_repeats_by_distance.csv", index=False)
print(SET, "done", len(D), "battles,", q.n, "compared")
