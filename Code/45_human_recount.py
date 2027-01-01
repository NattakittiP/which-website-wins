"""Second count of the check by people, without the code of 37 and without pandas.
Usage: python 45_human_recount.py <Results dir> <folder with the answers>   Stops with an error if a number of human_results.csv differs."""
import csv, pathlib, random, sys
from collections import defaultdict

R, folder = map(pathlib.Path, sys.argv[1:3])
read = lambda f: list(csv.DictReader(open(f, encoding="utf8")))
key = {k["id"]: k for k in read(R / "human_key.csv")}
is_low = {i: float(k["ratio"]) < float(k["thr"]) for i, k in key.items()}               # from the contrast itself, not from the column "below"
is_far = {i: abs(float(k["ratio"]) / float(k["thr"]) - 1) >= 0.10 for i, k in key.items()}
symbol = {i for i, k in key.items() if k["symbol"] == "True"}
rows = [r for f in sorted(folder.glob("human_R*.csv")) for r in read(f)]
hits, first, repeats = [], {}, defaultdict(list)
for r in rows:
    if r["part"] == "pair" and r["repeat"] == "0":
        hits.append((r["rater"], r["id"], r["answer"] == ("limit" if is_low[r["id"]] else "own")))
        first[r["rater"], r["id"]] = r["answer"]
for r in rows:
    if r["repeat"] == "1":
        repeats[r["rater"]].append(first[r["rater"], r["id"]] == r["answer"])
steady = {r for r, x in repeats.items() if sum(x) >= 4}
count = lambda keep: (sum(h for r, i, h in hits if keep(r, i)), sum(1 for r, i, h in hits if keep(r, i)))
mine = {"primary: at least 10% from the limit": count(lambda r, i: is_far[i]), "all texts": count(lambda r, i: True),
        "at least 10% from the limit, without the three symbols": count(lambda r, i: is_far[i] and i not in symbol), "closer than 10% to the limit": count(lambda r, i: not is_far[i]),
        "at least 10% from the limit, raters who gave the same answer in at least 4 of 5 repeats": count(lambda r, i: is_far[i] and r in steady),
        **{f"stratum {s}, at least 10% from the limit": count(lambda r, i: is_far[i] and key[i]["stratum"] == s) for s in "ABCD"}}
theirs = {r["measure"].replace("same side as the pixels, ", ""): r for r in read(R / "human_results.csv") if r["rater"] == "all"}
for name, (k, n) in mine.items():
    same = float(theirs[name]["k"]) == k and float(theirs[name]["n"]) == n
    print(f"{k:4d} of {n:3d} = {k / n:.4f}  {name}  {'same' if same else 'DIFFERENT'}")
    if not same: sys.exit("the counts differ")
# the interval once more, with other random numbers
g, raters, texts = random.Random(7), sorted({r for r, i, h in hits}), sorted({i for r, i, h in hits if is_far[i]})
far, out = [(r, i, h) for r, i, h in hits if is_far[i]], []
for _ in range(5000):
    a, b = defaultdict(int), defaultdict(int)
    for x in g.choices(raters, k=len(raters)): a[x] += 1
    for x in g.choices(texts, k=len(texts)): b[x] += 1
    w = sum(a[r] * b[i] for r, i, h in far)
    out.append(sum(a[r] * b[i] * h for r, i, h in far) / w)
out.sort()
lo, hi, t = out[124], out[4874], theirs["primary: at least 10% from the limit"]
print(f"interval {lo:.4f} to {hi:.4f}, file {float(t['lo']):.4f} to {float(t['hi']):.4f}")
if max(abs(lo - float(t["lo"])), abs(hi - float(t["hi"]))) > 0.02: sys.exit("the intervals differ")
print("recount agrees")
# exploratory, chosen after the main result was seen: matches by distance from the limit, for all texts
edges, table = [1, 1.1, 1.25, 1.5, 2, 3, 99], []
for a, b in zip(edges, edges[1:]):
    part = [h for r, i, h in hits for d in [float(key[i]["ratio"]) / float(key[i]["thr"])] if a <= max(d, 1 / d) < b]
    table.append([a, b, sum(part), len(part), round(sum(part) / len(part), 4)])
with open(R / "human_by_distance.csv", "w", newline="", encoding="utf8") as f:
    csv.writer(f).writerows([["factor_from", "factor_below", "matches", "answers", "share"], *table])
print(*table, sep="\n")
