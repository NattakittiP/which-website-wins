"""Results for the public pages. Usage: python 41_public_analyse.py <records.jsonl.gz> <order.csv.gz> <tranco zip> <output dir>
Writes public_flow.csv, public_pages.csv, public_tests.csv, public_shares.csv and public_engines.csv. No file holds the name of a website."""
import gzip, importlib.util, json, pathlib, sys

import numpy as np, pandas as pd
from scipy.stats import binomtest
from statsmodels.stats.multitest import multipletests

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import public_rules as rules
from rules import MAP

DRAWS = 5000
THREE = ("axe", "ibm", "hcs")


def wilson(k, n, z=1.959963984540054):
    p = k / n
    c, h = p + z * z / (2 * n), z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / (1 + z * z / n), (c + h) / (1 + z * z / n)


def contrast(record, arm, engine):
    """Text elements that the engine fails for contrast, or None if the engine gave no answer on this page."""
    rows = record[arm][engine].get("rows")
    return None if rows is None else {u for rule, outcome, u, tag in rows if outcome == "F" and u >= 0 and MAP[engine](rule, tag) == "contrast"}


def failures(record):
    """rule set -> elements it fails, or None without an answer"""
    out = {f"{e}, {lab}": contrast(record, arm, e) for e in THREE for lab, arm in (("as shipped", "scroll"), ("as rgb", "rgb"), ("as shipped, again", "again"))}
    for name, key, rule in (("alfa, as shipped", "alfa", "r69"), ("qualweb, as shipped", "qw", "QW-ACT-R37")):
        rows = record[key].get("rows")
        out[name] = None if rows is None else {u for r, o, u in rows if r == rule and o == "F" and u >= 0}
    return out


def page(place, part, r):
    items = [i for i in r["items"] if not i.get("disabled")]
    measured = {i["uid"] for i in items if i.get("ratio") is not None}
    below = {i["uid"] for i in items if i.get("ratio") is not None and i["ratio"] < i["thr"]}
    f = failures(r)
    row = dict(place=place, part=part, elements=r["elements"], outside=r["outside"], text=len(items), measured=len(measured), below=len(below), banner=r["banner"], slow=bool(r.get("slow")), sheets=r["sheets"]["all"], sheets_closed=r["sheets"]["closed"])
    for name, s in f.items():
        row[name] = np.nan if s is None else len(s)
        row[name + " | measured"] = np.nan if s is None else len(s & measured)
        row[name + " | below"] = np.nan if s is None else len(s & below)
    return row


def test(d, label, engine, what):
    """Sign test over pages. what: '' counts failures, ' | below' the failures that the pixels support."""
    x = d[[f"{engine}, {a}{what}" for a in ("as shipped", "as rgb", "as shipped, again")]]
    if what:
        x = x[d.below > 0]
    x = x.dropna()
    s = np.array([rules.direction(b, c, a) for b, c, a in x.itertuples(index=False)])
    up, down = int((s > 0).sum()), int((s < 0).sum())
    return dict(prediction=label, pages=len(x), more=up, fewer=down, same=len(x) - up - down, total_as_shipped=x.iloc[:, 0].sum(), total_as_rgb=x.iloc[:, 1].sum(), total_again=x.iloc[:, 2].sum(), p=binomtest(up, up + down).pvalue if up + down else 1.0)


def analyse(records, order, listed, out):
    c = rules.choose(records, order.place, listed)
    if c.waiting is not None:
        sys.exit(f"the visits are not finished: place {c.waiting} has no record")
    part = {**{p: "R" for p in c.random}, **{p: "M" for p in c.modern}}
    last = max(part) if c.full else rules.CAP
    flow = pd.Series({p: c.reasons.get(p, "part " + part.get(p, "?")) for p in order.place if p <= last}, dtype=object)
    flow.value_counts().rename_axis("outcome").rename("places").reset_index().to_csv(out / "public_flow.csv", index=False)
    P = pd.DataFrame([page(p, part[p], records[p]) for p in sorted(part)])
    P.to_csv(out / "public_pages.csv", index=False)
    R, M = P[P.part == "R"], P[P.part == "M"]

    T = pd.DataFrame([test(M, "E1 IBM reports more contrast failures once the colours are rgb()", "ibm", ""), test(M, "E2 HTML_CodeSniffer reports more", "hcs", ""), test(M, "E3 IBM finds a larger share of the text below the limit", "ibm", " | below")])
    T["tested"] = len(M) >= rules.MIN_PART
    T["p_holm"] = multipletests(T.p, method="holm")[1]
    T.loc[~T.tested, ["p", "p_holm"]] = np.nan
    T["supported"] = T.tested & (T.p_holm < .05) & (T.more > T.fewer)
    T.to_csv(out / "public_tests.csv", index=False)

    moved = pd.concat([(P[f"{e}, as shipped"] - P[f"{e}, as shipped, again"]).abs() > 0 for e in THREE], axis=1).any(axis=1)      # a missing answer is no change
    rows = []
    for name, d in (("R", R), ("M", M)):
        for lab, hit in (("text with a colour outside rgb()", d.outside > 0), (f"at least {rules.SHARE:.0%} of the text with such a colour", d.outside >= rules.SHARE), ("text below the limit in the pixels", d.below > 0), ("a count of failures that changes without any change by the study", moved[d.index]), ("a consent banner on more than a quarter of the view", d.banner > .25), ("a style sheet that Alfa cannot read", d.sheets_closed > 0)):
            lo, hi = wilson(hit.sum(), len(d)) if len(d) else (np.nan, np.nan)
            rows.append(dict(part=name, pages_with=lab, k=int(hit.sum()), n=len(d), share=hit.mean() if len(d) else np.nan, lo=lo, hi=hi))
        rows.append(dict(part=name, pages_with="(elements, not pages) visible text with a measured contrast", k=int(d.measured.sum()), n=int(d.text.sum()), share=d.measured.sum() / d.text.sum() if len(d) else np.nan))
    pd.DataFrame(rows).to_csv(out / "public_shares.csv", index=False)

    rows, names = [], [k for k in P.columns if k + " | below" in P.columns]
    for name, d in (("R", R), ("M", M)):
        for k in names:
            x = d[[k, k + " | measured", k + " | below", "below"]].dropna().to_numpy(float)
            if not len(x):
                continue
            w = np.vstack([np.ones(len(x)), np.random.default_rng(rules.SEED).multinomial(len(x), np.full(len(x), 1 / len(x)), size=DRAWS)]) @ x   # pages are drawn again, never single elements
            with np.errstate(invalid="ignore", divide="ignore"):
                right, found = w[:, 2] / w[:, 1], w[:, 2] / w[:, 3]
            ci = lambda v: (v[0], *(np.nanpercentile(v[1:], [2.5, 97.5]) if np.isfinite(v[1:]).any() else (np.nan, np.nan)))
            rows.append(dict(part=name, rule=k, pages=len(x), failures=int(x[:, 0].sum()), measured=int(x[:, 1].sum()), below=int(x[:, 2].sum()), **dict(zip(("supported_share", "supported_lo", "supported_hi"), ci(right))), all_below=int(x[:, 3].sum()), **dict(zip(("found_share", "found_lo", "found_hi"), ci(found)))))
    pd.DataFrame(rows).to_csv(out / "public_engines.csv", index=False)
    return flow, P, T


if __name__ == "__main__":
    spec = importlib.util.spec_from_file_location("run", HERE / "40_public_run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    source, order_file, list_file, out = map(pathlib.Path, sys.argv[1:5])
    records = {r["place"]: r for r in map(json.loads, gzip.open(source, "rt", encoding="utf8"))}
    flow, P, T = analyse(records, pd.read_csv(order_file, keep_default_na=False), set(run.read_list(list_file).domain[: rules.RANKS]), out)
    print(flow.value_counts().to_string(), "\n", T.round(4).to_string())
