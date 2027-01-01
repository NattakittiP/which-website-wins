"""Ties, same choices and opposite choices of each pair of engines, and the rate of opposite choices among the battles that both engines decide. Exploratory.
Same rule mapping, battles, prompt bootstrap and seed as 05_analyse.py and 30_full_analyse.py; stops if a count of reversals or ties differs from the stored ladders.
Usage: python 61_both_decide.py <Results folder>"""
import sys, json, gzip, itertools, pathlib, numpy as np, pandas as pd
from rules import shared, MAP
R, THREE = pathlib.Path(sys.argv[1]), ("axe", "ibm", "hcs"); src = (pathlib.Path(__file__).parent / "30_full_analyse.py").read_text(encoding="utf8")
exec(src[src.index("ARMS = ["):src.index("NAMED = ")])       # ARMS and contrast() of the locked script, which cannot be imported without running it
def five(r):
    a, b = ({e: shared(e, r[k][e]["rows"]) for e in THREE} for k in ("scroll", "rgb"))
    return {**{("five shared checks", f"{e}, as shipped"): len(a[e]) for e in THREE}, **{("five shared checks", f"{e}, as rgb"): len({x for x in a[e] if x[0] != "contrast"} | {x for x in b[e] if x[0] == "contrast"}) for e in THREE}}
def load(files, full):
    site, keep = {}, set(pd.read_csv(R / "colour_syntax_by_site.csv").iloc[:, 0])
    for l in itertools.chain.from_iterable(gzip.open(f, "rt", encoding="utf8") for f in files):
        r = json.loads(l)
        if r.get("err") or (r["census"]["text"] == 0 or any("rows" not in r[k][e] for k in ("load", "scroll", "rgb") for e in THREE) if full else r["site"] not in keep or (r["view"], r["scheme"], r["rep"]) != ("d", "light", 0)): continue
        site[r["site"]] = {**five(r), **({("contrast only", a): sum(v == "F" for v in d.values()) for a, d in contrast(r).items()} if full else {})}
    return site
def rows(name, site, D):
    D = D[[f"{i}_a" in site and f"{i}_b" in site for i in D.id]].reset_index(drop=True); c, u = pd.factorize(D.prompt)
    w = np.random.default_rng(20270616).multinomial(len(u), np.full(len(u), 1 / len(u)), size=2000)[:, c].astype(float); ci = lambda v: np.percentile(v, [2.5, 97.5])
    dec = lambda k: np.array([np.sign(site[f"{i}_b"][k] - site[f"{i}_a"][k]) for i in D.id]); out = []
    for rules, pairs in (("five shared checks", [(f"{e}, {arm}", f"{f}, {arm}") for e, f in itertools.combinations(THREE, 2) for arm in ("as shipped", "as rgb")]), ("contrast only", list(itertools.combinations([a for a in ARMS if "rgb" not in a], 2)))):
        prev = None
        for a, b in pairs if (rules, pairs[0][0]) in next(iter(site.values())) else []:
            x, y = dec((rules, a)), dec((rules, b)); o, both = x * y == -1, (x != 0) & (y != 0); boot = (w @ o) / (w @ both); rate = o.sum() / both.sum(); lo, hi = ci(boot)
            q = dict(battles=name, rules=rules, first=a, second=b, n=len(D), ties_first=int((x == 0).sum()), ties_second=int((y == 0).sum()), both_tie=int(((x == 0) & (y == 0)).sum()), same_website=int(((x == y) & both).sum()), opposite=int(o.sum()), both_decide=int(both.sum()), opposite_if_both_decide=rate, lo=lo, hi=hi, same_outcome=(x == y).mean())
            if a.endswith("rgb"): d = ci(boot - prev[1]); new = o & ~prev[2]; q |= dict(change=rate - prev[0], change_lo=d[0], change_hi=d[1], newly_opposite=int(new.sum()), of_these_same_website_before=int((new & prev[3]).sum()))
            prev = rate, boot, o, (x == y) & both; out.append(q)
    return out
H, M = pd.read_csv(R / "holdout_sample.csv"), pd.read_csv(R / "sample.csv")
T = pd.DataFrame(rows("new prompts", load([R / "raw/full_holdout_records.jsonl.gz"], True), H[~H.prompt_in_main.values]) + rows("main, first run", load(sorted((R / "raw").glob("audit_*.jsonl.gz")), False), M) + rows("main, pixel run", load([R / "raw/full_main_records.jsonl.gz"], True), M))
S = pd.read_csv(R / "colour_syntax_ladder.csv").set_index("pair")
for name, f, s in (("new prompts", "full_holdout_ladder.csv", "new prompts"), ("main, pixel run", "full_main_ladder.csv", "all")):
    L = pd.read_csv(R / f); L = L[L.battles == s]; t = T[T.battles == name]
    for q in L[L.kind == "contrast only"].itertuples(): z = t[(t.rules == "contrast only") & (t["first"] == q.first) & (t.second == q.second)].iloc[0]; assert (z.n, z.opposite, z.ties_first, z.ties_second) == (q.n, q.before, q.ties_first, q.ties_second), q
    for q in L[L.kind.isna()].itertuples(): assert list(t[(t.rules == "five shared checks") & t["first"].str.startswith(q.first) & t.second.str.startswith(q.second)].opposite) == [q.before, q.after], q
for p, q in S.iterrows(): e, f = p.split(" vs "); assert list(T[(T.battles == "main, first run") & T["first"].str.startswith(e) & T.second.str.startswith(f)].opposite) == [q.reversed_as_shipped, q.reversed_rgb], p
T.to_csv(R / "both_decide.csv", index=False); print(T.drop(columns=["both_tie", "ties_first", "ties_second"]).round(4).to_string())
