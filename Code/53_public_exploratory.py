"""Exploratory looks at the public pages, written after the results of 41_public_analyse.py were known. No test here is part of the locked plan.
Usage: python 53_public_exploratory.py <records.jsonl.gz> <order.csv.gz> <tranco zip> <Results folder>. Writes public_exploratory.csv. No website is named."""
import collections, gzip, importlib.util, json, pathlib, sys

import numpy as np, pandas as pd
from scipy.stats import binomtest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import public_rules as rules


def wilson(k, n, z=1.959963984540054):
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


assert np.allclose(wilson(7, 10), (0.39677814746114537, 0.8922087325936989))
source, order, zipped, out = map(pathlib.Path, sys.argv[1:5])
spec = importlib.util.spec_from_file_location("run", pathlib.Path(__file__).with_name("40_public_run.py"))
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
rec = {r["place"]: r for r in map(json.loads, gzip.open(source, "rt", encoding="utf8"))}
P = pd.read_csv(out / "public_pages.csv")
M, last = P[P.part == "M"].set_index("place"), P.place.max()
rows = []
add = lambda look, what, value, n=None, lo=None, hi=None, p=None: rows.append(dict(look=look, what=what, value=value, n=n, lo=lo, hi=hi, p=p))

# how common the colours are: every usable page up to the last page of part M, also those left out of part M; no site twice
chosen = rules.choose(rec, pd.read_csv(order, keep_default_na=False).place, set(run.read_list(zipped).domain[: rules.RANKS]))
usable = [rec[p] for p in [*chosen.random, *chosen.modern, *(p for p, why in chosen.reasons.items() if why.startswith("usable"))]]
flow = pd.read_csv(out / "public_flow.csv").set_index("outcome").places
assert len(usable) == flow["usable, too few colours outside rgb()"] + 100 and max(chosen.modern) == last
for name, limit in (("any colour outside rgb()", 1e-12), ("at least 10% of the text", rules.SHARE), ("at least half of the text", .5)):
    k = sum(r["outside"] >= limit for r in usable)
    add("how common", name, k / len(usable), len(usable), *wilson(k, len(usable)))
    add("how common", name + ", pages", k, len(usable))

# notation of the text colour or background, text elements and pages of part M
els, pages = collections.Counter(), collections.Counter()
for p in M.index:
    forms = collections.Counter()
    for pair, v in rec[p]["census"]["syn"].items():
        for f in set(pair.split("|")) - {"rgb"}:
            forms[f] += v
    els.update(forms), pages.update(forms.keys())
for f in pages:
    add("notation, part M", f + ", text elements", els[f], int(M.elements.sum())), add("notation, part M", f + ", pages", pages[f], len(M))

# the three tests on other sets of pages
d = lambda t, e, w="": np.array([rules.direction(a, b, c) for a, b, c in t[[f"{e}, {x}{w}" for x in ("as shipped", "as rgb", "as shipped, again")]].dropna().itertuples(index=False)])
calm = ~pd.concat([M[f"{e}, as shipped"].ne(M[f"{e}, as shipped, again"]) & M[f"{e}, as shipped, again"].notna() for e in ("axe", "ibm", "hcs")], axis=1).any(axis=1)
for name, keep in (("all pages", M.below >= 0), ("without a large banner or slow loading", (M.banner <= .25) & ~M.slow), ("counts equal before and after", calm), ("at least half of the text measured", M.measured >= .5 * M.text), ("at least half of the text with such colours", M.outside >= .5), ("less than half", M.outside < .5)):
    for label, e, w in (("IBM reports more", "ibm", ""), ("HTML_CodeSniffer reports more", "hcs", ""), ("IBM finds more", "ibm", " | below"), ("axe-core reports more", "axe", ""), ("HTML_CodeSniffer finds more", "hcs", " | below"), ("axe-core finds more", "axe", " | below")):
        t = M[keep & (M.below > 0)] if w else M[keep]
        s = d(t, e, w)
        up, down = int((s > 0).sum()), int((s < 0).sum())
        add(f"direction, {name}", f"{label}: more", up, len(s), p=binomtest(up, up + down).pvalue if up + down else 1.0), add(f"direction, {name}", f"{label}: fewer", down, len(s))

# no single page carries the sums
for e in ("axe", "ibm", "hcs", "alfa", "qualweb"):
    x = M[[f"{e}, as shipped | measured", f"{e}, as shipped | below", "below"]].to_numpy(float)
    drop = x.sum(0) - x
    for name, v in (("supported", drop[:, 1] / drop[:, 0]), ("found", drop[:, 1] / drop[:, 2])):
        base = x[:, 1].sum() / x[:, 0 if name == "supported" else 2].sum()
        add("one page left out, part M", f"{e}, {name}", base, len(x), v.min(), v.max())
    wrong = np.sort(x[:, 0] - x[:, 1])[::-1]
    add("one page left out, part M", f"{e}, share of unsupported failures on the three pages with most", wrong[:3].sum() / wrong.sum() if wrong.sum() else np.nan, int(wrong.sum()))

# low-contrast text that none of the three engines fails, in either part; and sent to review by none
for part in "RM":
    n = none = silent = 0
    for p in P[P.part == part].place:
        for i in rec[p]["items"]:
            if not i.get("disabled") and i.get("ratio") is not None and i["ratio"] < i["thr"]:
                n, none, silent = n + 1, none + ("F" not in i["s"]), silent + (not set(i["s"]) & set("FU"))
    assert n == P[P.part == part].below.sum()
    add(f"low-contrast text, part {part}", "failed by none of the three", none / n, n), add(f"low-contrast text, part {part}", "neither failed nor sent to review", silent / n, n)

D = pd.DataFrame(rows)
D.to_csv(out / "public_exploratory.csv", index=False)
print(D.to_string())
