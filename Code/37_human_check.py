"""Check by people of the contrast measured from pixels. Three parts:
  sample   <Results dir>                                   -> human_candidates.csv, four strata in random order (run before the pictures are taken)
  kit      <Results dir> <folder with crops.jsonl> <kit dir>   -> one offline page for the raters, human_plan.csv (who sees what) and human_key.csv (not for the raters)
  analyse  <Results dir> <folder with human_R1.csv ... human_R10.csv>   -> human_results.csv, human_by_text.csv
Design and predictions: Docs/Supplementary/Supplementary_human-contrast-check.md"""
import re, sys, json, pathlib, numpy as np, pandas as pd
SEED, PER, RESERVE, REPEATS, NEAR = 20270616, 25, dict(A=90, B=48, C=90, D=48), 5, 0.10; R = pathlib.Path(sys.argv[2])
SYMBOLS = {"B21", "B29", "B38"}                                 # an ellipsis, a musical note and a cross: seen by the assistant in the pictures before any rating
def wilson(k, n, z=1.959963984540054): p = k / n; c, h = p + z * z / (2 * n), z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)); return (c - h) / (1 + z * z / n), (c + h) / (1 + z * z / n)
assert abs(wilson(7, 10)[0] - .39677814746114537) < 1e-12
def fleiss(c):                                                  # items x answers, counts; agreement beyond chance, the raters may differ between items
    c = np.asarray(c, float); c = c[c.sum(1) > 1]; n = c.sum(1); p = ((c * c).sum(1) - n) / (n * (n - 1)); e = ((c.sum(0) / c.sum()) ** 2).sum(); return (p.mean() - e) / (1 - e) if e < 1 else 1.0
assert fleiss([[2, 0], [0, 2]]) == 1 and abs(fleiss([[2, 0], [2, 0], [0, 2], [1, 1]]) - 7 / 15) < 1e-12
def plan(strata):
    """R1..R10 -> rows (item, shipped text on the left, repeat). Each text gets three raters, each rater 30 texts, 7 or 8 of each stratum, the shipped text on the left in 15."""
    g = np.random.default_rng(SEED + 3); strata = np.asarray(strata); line = [i for s in sorted(set(strata)) for i in g.permutation(np.flatnonzero(strata == s))]; seen = [[] for _ in range(10)]; third = (1, 2, 3, 4, 6, 7, 8, 9, 1, 2)
    for p, i in enumerate(line):
        for j, shift in enumerate((0, 5, third[p // 10])): seen[(p + shift) % 10].append((int(i), (j + p // 10) % 2 == 0))
    out = {}
    for r, x in enumerate(seen): x = [x[k] for k in g.permutation(len(x))]; again = [x[k] for k in g.choice(len(x) // 2, REPEATS, replace=False)]; out[f"R{r + 1}"] = [(i, int(l), 0) for i, l in x] + [(i, int(not l), 1) for i, l in again]
    return out
def sample():
    I = pd.read_csv(R / "census_elements.csv", low_memory=False); I = I[I.verdict.isin(["below", "above"]) & ~I.pictograph.astype(bool) & ~I.moving.astype(bool)]; b, al, fl = I.verdict == "below", I["mode"] == "all", I.flagged.astype(bool); s_any = I[["axe_s", "ibm_s", "hcs_s"]].astype(bool)
    S = {"A low, IBM and HTML_CodeSniffer silent": b & fl & ~s_any.ibm_s & ~s_any.hcs_s, "B low, no engine fails it": b & al & ~fl, "C engine fails it, pixels do not": ~b & s_any.any(axis=1), "D no engine fails it, pixels do not": ~b & al & ~fl}
    g, used, out = np.random.default_rng(SEED), set(), []
    for k in sorted(S, key=lambda k: "BDCA".index(k[0])):   # B and D first: they exist only in 99 battles. One element per battle; a website is drawn before an element, so that large pages do not dominate
        D = I[S[k]]; order = [x for x in g.permutation(sorted(D.site.unique()))]; n = 0
        for site in order:
            if n == RESERVE[k[0]]: break
            if site[:-2] in used: continue
            e = D[D.site == site].sort_values("uid"); e = e.iloc[int(g.integers(len(e)))]; used.add(site[:-2]); n += 1; out.append(dict(stratum=k[0], place=n, site=site, uid=e.uid, ratio=e.ratio, thr=e.thr))
        print(k, "| elements", len(D), "websites", D.site.nunique(), "| candidates", n)
    pd.DataFrame(out).sort_values(["place", "stratum"]).to_csv(R / "human_candidates.csv", index=False)
def kit():
    C = [json.loads(l) for l in open(pathlib.Path(sys.argv[3]) / "crops.jsonl", encoding="utf8")]; ok = [c for c in C if c.get("own")]; g = np.random.default_rng(SEED + 1); ok = [ok[i] for i in g.permutation(len(ok))]; assert len(ok) == 4 * PER and pd.Series([c["stratum"] for c in ok]).value_counts().eq(PER).all()
    K = pathlib.Path(sys.argv[4]); K.mkdir(parents=True, exist_ok=True); items = [dict(id=f"T{i + 1:03d}", w=c["width"], h=c["height"], p=c["own"], q=c["picture"]) for i, c in enumerate(ok)]; page = (pathlib.Path(__file__).parent / "human_kit.html").read_text(encoding="utf8"); P = plan([c["stratum"] for c in ok]); assert page.count("/*ITEMS*/[]") == page.count("/*PLAN*/{}") == 1
    (K / "rate_text.html").write_text(page.replace("/*ITEMS*/[]", json.dumps(items)).replace("/*PLAN*/{}", json.dumps(P)), encoding="utf8")
    pd.DataFrame([dict(rater=r, order=n + 1, id=items[i]["id"], own_left=l, repeat=a) for r, x in P.items() for n, (i, l, a) in enumerate(x)]).to_csv(R / "human_plan.csv", index=False)
    pd.DataFrame([dict(id=t["id"], **{k: c[k] for k in ("stratum", "site", "uid", "ratio", "ref", "thr", "px", "bold", "opacity")}, below=c["ratio"] < float(c["thr"]), near=abs(c["ratio"] / float(c["thr"]) - 1) < NEAR, symbol=c["stratum"] + str(c["place"]) in SYMBOLS) for t, c in zip(items, ok)]).to_csv(R / "human_key.csv", index=False)
    pd.DataFrame([dict(stratum=c["stratum"], why=c.get("why", "used")) for c in C]).value_counts().sort_index().rename("candidates").reset_index().to_csv(R / "human_flow.csv", index=False); print(pd.read_csv(R / "human_flow.csv").to_string()); print(pd.read_csv(R / "human_key.csv").groupby("stratum")[["below", "near"]].sum())
def load(folder, plan_file):
    """All answers in one table. A file counts only if it holds exactly the pictures that the plan gave to its rater."""
    P = pd.read_csv(plan_file); T = []
    for f in sorted(pathlib.Path(folder).iterdir()):
        if not (m := re.fullmatch(r"human_(R\d+)\.csv", f.name)): continue
        D = pd.read_csv(f); want = P[P.rater == m[1]]; got = D[D.part == "pair"]; read = D[D.part == "read"]; col = ["id", "own_left", "repeat"]
        assert len(want) and (D.rater == m[1]).all() and got[col].values.tolist() == want[col].values.tolist() and read[col].values.tolist() == want[want["repeat"] == 0][col].values.tolist(), f"{f.name} does not hold the pictures planned for {m[1]}: incomplete, renamed or from an older page"
        assert D.answer[D.part == "pair"].isin(["own", "limit", "same"]).all() and D.answer[D.part == "read"].isin(["easy", "hard", "unreadable"]).all(), f"{f.name} has an unknown answer"; T.append(D)
    assert len(T) >= 2, "fewer than two answer files"; return pd.concat(T, ignore_index=True)
def analyse(folder, key, plan_file, out):
    K = pd.read_csv(key).set_index("id"); D = load(folder, plan_file).join(K[["stratum", "below", "near", "symbol"]], on="id"); names = sorted(D.rater.unique(), key=lambda r: int(r[1:])); o = []
    P, Q, again = D[(D.part == "pair") & (D["repeat"] == 0)].copy(), D[D.part == "read"], D[D["repeat"] == 1]; P["hit"] = P.answer == np.where(P.below, "limit", "own"); far = ~P.near
    same = (again.set_index(["rater", "id"]).answer == P.set_index(["rater", "id"]).answer.reindex(pd.MultiIndex.from_frame(again[["rater", "id"]])).values).groupby("rater").mean()
    def share(lab, m):                                        # raters and texts are both drawn again, so that the interval holds for other people and other texts
        x = P[m]; a, ra = pd.factorize(x.rater); b, tb = pd.factorize(x.id); g = np.random.default_rng(SEED + 2); h = x.hit.values.astype(float)
        w = g.multinomial(len(ra), np.full(len(ra), 1 / len(ra)), size=5000)[:, a] * g.multinomial(len(tb), np.full(len(tb), 1 / len(tb)), size=5000)[:, b]; lo, hi = np.nanpercentile((w @ h) / np.where(w.sum(1) > 0, w.sum(1), np.nan), [2.5, 97.5]); o.append(dict(rater="all", measure="same side as the pixels, " + lab, k=int(h.sum()), n=len(h), value=h.mean(), lo=lo, hi=hi))
    share("primary: at least 10% from the limit", far); share("all texts", far | True); share("at least 10% from the limit, without the three symbols", far & ~P.symbol); share("closer than 10% to the limit", ~far)
    steady = P.rater.isin(same.index[same >= .8]); share("at least 10% from the limit, raters who gave the same answer in at least 4 of 5 repeats", far & steady) if steady.any() else None
    for s in sorted(K.stratum.unique()): share(f"stratum {s}, at least 10% from the limit", far & (P.stratum == s))
    text = P.groupby("id").hit.agg(["sum", "size"]).reindex(K.index).fillna(0).astype(int); m = (~K.near & (text["size"] > 0)).values; major = (text["sum"] > text["size"] / 2).values[m]; lo, hi = wilson(major.sum(), m.sum()); o.append(dict(rater="all", measure="texts on which more than half of their raters match the pixels, at least 10% from the limit", k=int(major.sum()), n=int(m.sum()), value=major.mean(), lo=lo, hi=hi))
    for r in names: x = P.hit[far & (P.rater == r)]; lo, hi = wilson(x.sum(), len(x)); o += [dict(rater=r, measure="same side as the pixels, at least 10% from the limit", k=int(x.sum()), n=len(x), value=x.mean(), lo=lo, hi=hi), dict(rater=r, measure="same answer in the repeats", value=same[r])]
    o.append(dict(rater="all", measure="pairs answered with no difference", k=int((P.answer == "same").sum()), n=len(P), value=(P.answer == "same").mean()))
    for lab, q in (("shipped text below the limit", Q.own_left.eq(1) & Q.below), ("shipped text at or above the limit", Q.own_left.eq(1) & ~Q.below), ("text painted at the limit", Q.own_left.eq(0))): o += [dict(rater="all", measure=f"reading: {a}, {lab}", k=int((Q.answer[q] == a).sum()), n=int(q.sum()), value=(Q.answer[q] == a).mean()) for a in ("easy", "hard", "unreadable")]
    o += [dict(rater="all", measure="Fleiss' kappa, pairs", n=len(K), value=fleiss(pd.crosstab(P.id, P.answer))), dict(rater="all", measure="prediction supported: lower limit of the primary share above 0.75", n=len(names), value=float(o[0]["lo"] > .75))]
    pd.DataFrame(dict(id=K.index, stratum=K.stratum, matches=text["sum"].values, raters=text["size"].values)).to_csv(pathlib.Path(out).with_name("human_by_text.csv"), index=False); O = pd.DataFrame(o); O.to_csv(out, index=False); return O
if __name__ == "__main__":
    if sys.argv[1] == "analyse": print(analyse(sys.argv[3], R / "human_key.csv", R / "human_plan.csv", R / "human_results.csv").round(4).to_string())
    else: dict(sample=sample, kit=kit)[sys.argv[1]]()
