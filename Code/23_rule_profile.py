"""Which rules make up each engine's failures at the reference load. Usage: python 23_rule_profile.py <audit workdir> <results dir>. Writes rule_profile.csv, and rule_removal.csv: reversals between axe-core and IBM when IBM's largest unshared rule is left out (exploratory)."""
import sys, json, glob, collections, pandas as pd
from rules import MAP, native
W, R = sys.argv[1], sys.argv[2]; ok = set(pd.read_csv(R + "/contrast_by_site.csv").site); n, sites, cnt = collections.Counter(), collections.defaultdict(set), {}
for f in glob.glob(W + "/audit_*.jsonl"):
    for line in open(f, encoding="utf8"):
        if '"view":"d","scheme":"light","rep":0' not in line[:200]: continue
        r = json.loads(line)
        if r["site"] not in ok: continue
        cnt[r["site"]] = [len(native(r["load"]["axe"]["rows"])), len(native(r["load"]["ibm"]["rows"])), len([x for x in native(r["load"]["ibm"]["rows"]) if x[0] != "svg_graphics_labelled"])]
        for e in MAP:
            tag = {(x[0], x[2]): x[3] for x in r["load"][e]["rows"] if x[1] == "F"}
            for rule, uid in native(r["load"][e]["rows"]): c = MAP[e](rule, tag[rule, uid]) or "not shared"; n[e, rule, c] += 1; sites[e, rule, c].add(r["site"])
T = pd.DataFrame([dict(engine=e, rule=r, shared_check=c, failures=k, sites=len(sites[e, r, c])) for (e, r, c), k in n.items()]).sort_values(["engine", "failures"], ascending=[True, False]); T["share"] = T.failures / T.groupby("engine").failures.transform("sum")
T.to_csv(R + "/rule_profile.csv", index=False); ids = sorted({s[:-2] for s in ok}); d = [[(cnt[i + "_b"][k] > cnt[i + "_a"][k]) - (cnt[i + "_b"][k] < cnt[i + "_a"][k]) for i in ids] for k in range(3)]
X = pd.DataFrame([dict(ibm_rules=lab, n=len(ids), reversed=sum(a * b == -1 for a, b in zip(d[0], d[k])), changed=sum(a != b for a, b in zip(d[0], d[k])), ties_ibm=d[k].count(0)) for k, lab in ((1, "all"), (2, "without svg_graphics_labelled"))]); X.to_csv(R + "/rule_removal.csv", index=False); print(X.to_string()); pd.set_option("display.width", 220, "display.max_colwidth", 70); print(T.groupby("engine").head(12).round(4).to_string()); print(T.groupby(["engine", "shared_check"]).failures.sum().unstack(fill_value=0)); print(T.groupby("engine").rule.nunique(), T.groupby("engine").failures.sum())
