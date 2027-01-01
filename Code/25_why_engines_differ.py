"""Exploratory: what each engine says about contrast failures of the others, with colours as shipped and as rgb. Usage: python 25_why_engines_differ.py <audit workdir> <results dir>
HTML_CodeSniffer names its reason in the message code (Alpha, BgImage, Abs). Writes disagreement_reasons.csv, notation_positions.csv, notation_errors_ibm.csv."""
import sys, json, glob, collections, pandas as pd
W, R = sys.argv[1], sys.argv[2]; ok = set(pd.read_csv(R + "/contrast_by_site.csv").site); n, pos = collections.Counter(), collections.Counter()
WHY = {"Alpha": "needs review: transparent colour", "BgImage": "needs review: background image or gradient", "Abs": "needs review: positioned element", "Fail": "fails it"}
def out(rows):
    o = {e: {} for e in ("axe", "ibm", "hcs")}
    for e in o:
        for rule, v, u, tag in rows[e]["rows"]:
            if e == "hcs":
                if "1_4_3.G18" not in rule and "1_4_3.G145" not in rule: continue
                v = WHY[rule.split(".")[-1]]
            elif rule not in ("color-contrast", "text_contrast_sufficient"): continue
            else: v = {"F": "fails it", "U": "needs review", "P": "passes it"}[v]
            if o[e].get(u) != "fails it": o[e][u] = v
    return o
for f in glob.glob(W + "/audit_*.jsonl"):
    for line in open(f, encoding="utf8"):
        if '"view":"d","scheme":"light","rep":0' not in line[:200]: continue
        r = json.loads(line)
        if r["site"] not in ok: continue
        for k, c in r["census_s"]["syn"].items(): pos[tuple("rgb" if x == "rgb" else "other notation" for x in k.split("|"))] += c
        for arm, lab in (("scroll", "as shipped"), ("rgb", "as rgb")):
            o = out(r[arm])
            for a in o:
                for u, v in o[a].items():
                    if v == "fails it":
                        for b in o:
                            if b != a: n[lab, a, b, o[b].get(u, "no contrast result")] += 1
T = pd.DataFrame([dict(colours=c, failed_by=a, other=b, other_says=v, elements=k) for (c, a, b, v), k in n.items()]).sort_values(["colours", "failed_by", "other", "elements"], ascending=[False, True, True, False]); T["share"] = T.elements / T.groupby(["colours", "failed_by", "other"]).elements.transform("sum"); T.to_csv(R + "/disagreement_reasons.csv", index=False)
pd.set_option("display.width", 200); print(T.round(4).to_string())
Q = pd.DataFrame([dict(text=a, background=b, elements=k) for (a, b), k in pos.most_common()]); Q["share"] = Q.elements / Q.elements.sum(); Q.to_csv(R + "/notation_positions.csv", index=False); print(Q.round(4).to_string())
E = pd.read_csv(R + "/census_elements.csv", low_memory=False, usecols=["flagged", "s", "r", "verdict"]); E = E[E.flagged & E.verdict.isin(["below", "above"])]; name = dict(F="fails", P="passes", U="needs review"); name["-"] = "no result"
V = E.assign(ibm_as_shipped=E.s.str[1].map(name), ibm_as_rgb=E.r.str[1].map(name)).groupby(["ibm_as_shipped", "ibm_as_rgb", "verdict"]).size().unstack(fill_value=0).reset_index(); V.to_csv(R + "/notation_errors_ibm.csv", index=False); print(V.to_string())
