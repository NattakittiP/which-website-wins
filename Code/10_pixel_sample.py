"""Draw the stratified element sample for the rendered-pixel check.
Usage: python 10_pixel_sample.py <workdir> <failed_cells.csv or -> <sample.csv or -> <per stratum> <out.csv>
Stratum = which engines report a contrast failure on the element (axe, IBM, HTML_CodeSniffer), separately for colours as shipped and as rgb.
FFF and the six mixed patterns make up the frame; PP- (axe-core and IBM pass, no HTML_CodeSniffer failure) is a control."""
import sys, json, glob, pandas as pd
from rules import MAP
W, bad, plan, n, out = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
use = None
if plan != "-":
    D, B = pd.read_csv(plan), pd.read_csv(bad); lost = set(B.site[(B.scheme == "light")]); use = {f"{i}_{s}" for i in D.id if not {f"{i}_a", f"{i}_b"} & lost for s in "ab"}
def outcomes(rows_by_engine):
    o = {}
    for k, e in enumerate(("axe", "ibm", "hcs")):
        for rule, oc, uid, tag in rows_by_engine[e]["rows"]:
            if uid >= 0 and MAP[e](rule, tag) == "contrast":
                q = o.setdefault(uid, ["-", "-", "-", tag]); q[k] = max(q[k], oc, key="-PUF".index)
    return o
if __name__ == "__main__":
    rows, sites = [], 0
    for f in sorted(glob.glob(W + "/audit_*.jsonl")):
        for r in map(json.loads, open(f, encoding="utf8")):
            if (r["view"], r["scheme"], r["rep"]) != ("d", "light", 0) or "rgb" not in r or (use is not None and r["site"] not in use): continue
            sites += 1
            for arm in ("scroll", "rgb"):
                for uid, q in outcomes(r[arm]).items():
                    v = "".join("F" if x == "F" else "." for x in q[:3])
                    if v == "...": v = "PP-" if q[:3] == ["P", "P", "-"] else None
                    if v: rows.append((r["site"], arm, v, uid, q[3], "".join(q[:3])))
    F = pd.DataFrame(rows, columns=["site", "arm", "stratum", "uid", "tag", "outcomes"]).sort_values(["arm", "stratum", "site", "uid"]).reset_index(drop=True)
    N = F.groupby(["arm", "stratum"]).size().rename("N"); print("sites", sites); print(N.to_string())
    pick = F.groupby(["arm", "stratum"], group_keys=False).sample(frac=1, random_state=20270616).groupby(["arm", "stratum"]).head(n)
    pick.join(N, on=["arm", "stratum"]).sort_values(["site", "arm", "uid"]).to_csv(out, index=False); print("sampled", len(pick), "elements on", pick.site.nunique(), "sites")
