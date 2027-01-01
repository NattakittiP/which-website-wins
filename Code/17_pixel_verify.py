"""Second count of the pixel results with plain Python, sharing no code with 13 or 15.
Usage: python 17_pixel_verify.py <results dir> sample <pixel prefix> | census <census prefix> <sample.csv>"""
import sys, csv, json, glob, math
from collections import Counter, defaultdict
RES, KIND, PRE = sys.argv[1:4]; ok = bad = 0
def rows(f): return list(csv.DictReader(open(f"{RES}/{f}", encoding="utf8")))
def raw(): return [json.loads(l) for f in sorted(glob.glob(PRE + "_*.jsonl")) for l in open(f, encoding="utf8")]
def check(what, mine, theirs):
    global ok, bad; same = abs(float(mine) - float(theirs)) < 1e-9; ok += same; bad += not same
    if not same: print("DIFFERS", what, mine, theirs)
def lum(c): return sum(w * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for w, v in zip((.2126, .7152, .0722), (x / 255 for x in c)))
def kind(i):
    if i.get("ratio") is None: return "not measured"
    big = i["px"] >= 24 or (i["px"] >= 56 / 3 - .01 and i["bold"]); t = 3 if big else 4.5; assert t == i["thr"], i
    return "above" if i["ratio"] >= t else "exempt" if i["disabled"] else "below"
if KIND == "sample":
    names = {"axe": {"color-contrast"}, "ibm": {"text_contrast_sufficient"}}
    def fails(i): return "".join("F" if any(o == "F" and (r in names[e] if e in names else ("G18.Fail" in r or "G145.Fail" in r) and "1_4_3" in r) for r, o, *_ in i["again"][e]) else "." for e in ("axe", "ibm", "hcs"))
    M = {(r["site"], i["arm"], str(i["uid"])): i for r in raw() for i in r["items"]}; C = defaultdict(Counter)
    for q in rows("pixel_sample.csv"):
        i = M.get((q["site"], q["arm"], q["uid"])); want = "..." if q["stratum"] == "PP-" else q["stratum"]
        C[q["arm"], q["stratum"]][kind(i) if i and not i.get("gone") and "again" in i and i["tag"] == q["tag"] and fails(i) == want else "not relocated"] += 1
    for q in rows("pixel_strata.csv"):
        c = C[q["arm"], q["stratum"]]; [check((q["arm"], q["stratum"], k), c[k], q[k]) for k in ("below", "exempt", "above")]; check((q["stratum"], "nm"), c["not measured"], q["not_measured"]); check((q["stratum"], "relocated"), sum(c.values()) - c["not relocated"], q["relocated"])
    N = {(q["arm"], q["stratum"]): int(q["frame"]) for q in rows("pixel_strata.csv")}
    for q in [q for q in rows("pixel_engines.csv") if q["analysis"] == "main"]:
        k = ("axe", "ibm", "hcs").index(q["engine"]); b = m = tot = 0
        for (a, s), c in C.items():
            if a != q["arm"] or s == "PP-": continue
            n = sum(c.values()) - c["not relocated"]; w = N[a, s] / n; tot += w * c["below"]
            if s[k] == "F": b += w * c["below"]; m += w * (n - c["not measured"])
        check((q["arm"], q["engine"], "confirmed"), b / m, q["confirmed"]); check((q["arm"], q["engine"], "found"), b / tot, q["found"])
else:
    R = {r["site"]: r for r in raw() if not r.get("err")}; ids = [q for q in csv.DictReader(open(sys.argv[4], encoding="utf8")) if q["id"] + "_a" in R and q["id"] + "_b" in R]; use = {q["id"] + x for q in ids for x in ("_a", "_b")}
    P = {e: (lambda v, k=k: v[k] == "F") for k, e in enumerate(("axe", "ibm", "hcs"))}; P["any"] = lambda v: "F" in v; P["two"] = lambda v: v.count("F") > 1
    fl = [(s, i, kind(i)) for s in use for i in R[s]["items"] if "F" in i["s"] + i["r"]]; ref = Counter(s for s, _, k in fl if k == "below")
    drift = max((abs((max(a, b) + .05) / (min(a, b) + .05) - i["ratio"]) for _, i, k in fl if k != "not measured" and i["p05"] == i["p95"] for a, b in [(lum(i["fg"]), lum(i["bg"]))]), default=0); print("largest difference between the ratio and one recomputed from the stored colours, flat elements:", drift)
    for q in [q for q in rows("census_engines.csv") if q["analysis"] == "main"]:
        a = "s" if q["colours"] == "as shipped" else "r"; c = Counter(k for _, i, k in fl if P[q["rule"]](i[a])); [check((q["colours"], q["rule"], k), c[k], q[k.replace(" ", "_")]) for k in ("below", "exempt", "above", "not measured")]
        q["confirmed"] and check((q["rule"], "confirmed"), c["below"] / (sum(c.values()) - c["not measured"]), q["confirmed"]); check((q["rule"], "found"), c["below"] / sum(ref.values()), q["found"])
    sg = lambda c, i: (c[i + "_b"] > c[i + "_a"]) - (c[i + "_b"] < c[i + "_a"])
    for q in [q for q in rows("census_battles.csv") if q["analysis"] == "main"]:
        a = "s" if q["colours"] == "as shipped" else "r"; c = Counter(s for s, i, _ in fl if P[q["rule"]](i[a])); d = [(sg(c, z["id"]), sg(ref, z["id"])) for z in ids]
        check((q["colours"], q["rule"], "opposite"), sum(x * y < 0 for x, y in d), q["opposite"]); check((q["colours"], q["rule"], "same"), sum(x == y for x, y in d), q["same"]); check(("n",), len(d), q["n"])
print(f"{ok} of {ok + bad} values match"); sys.exit(bad > 0)
