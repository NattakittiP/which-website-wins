"""Second count of the main results of the full measurement with plain Python, from the packed records. Shares no code with 30_full_analyse.py or rules.py.
Usage: python 47_full_verify.py <records .jsonl.gz> <sample csv> <main|holdout> <folder with full_<set>_*.csv> [census_sites.csv]
Counts must be equal. Interval limits come from another random generator, so they may differ by up to 0.006."""
import sys, csv, json, gzip, random, pathlib
from math import comb
SRC, SAMPLE, SET, OUT = sys.argv[1:5]; HERE = pathlib.Path(__file__).parent; W = json.load(open(HERE / "lighthouse-weights.json"))["weights"]; ok = bad = 0
table = lambda f: list(csv.DictReader(open(f, encoding="utf8"))); res = lambda k: table(f"{OUT}/full_{SET}_{k}.csv")
def check(what, mine, theirs, tol=1e-9):
    global ok, bad; same = abs(float(mine) - float(theirs)) <= tol; ok += same; bad += not same
    if not same: print("DIFFERS", what, mine, theirs)
HB = ("Button", "InputButton", "InputSubmit", "InputReset")
def kind(e, rule, tag):                                       # which of the five shared checks a rule belongs to
    if e == "axe": return {"color-contrast": "contrast", "image-alt": "alt", "input-image-alt": "alt", "label": "label", "select-name": "label", "button-name": "button", "input-button-name": "button", "link-name": "link"}.get(rule, "")
    if e == "ibm": return ("button" if tag == "BUTTON" else "label") if rule == "input_label_exists" else {"text_contrast_sufficient": "contrast", "img_alt_valid": "alt", "a_text_purpose": "link"}.get(rule, "")
    if "1_4_3.G18.Fail" in rule or "1_4_3.G145.Fail" in rule: return "contrast"
    if "1_1_1.H30.2" in rule or ".H91.A.NoContent" in rule: return "link"
    if "1_1_1.H37" in rule or "1_1_1.H36" in rule: return "alt"
    for part in rule.split(".H91.")[1:]:
        t, _, rest = part.partition(".")
        if rest.startswith("Name"): return "button" if t in HB else "label" if t.startswith("Input") or t in ("Select", "Textarea") else ""
    return "label" if "1_3_1.F68" in rule else ""
N, below, seen_el, left = {}, {}, dict(all=0, measured=0, below=0), 0; per = {}
for line in gzip.open(SRC, "rt", encoding="utf8"):
    r = json.loads(line)
    if r.get("err") or any("rows" not in r[k][e] for k in ("load", "scroll", "rgb") for e in ("axe", "ibm", "hcs")) or r["census"]["text"] == 0: left += 1; continue
    s = r["site"]; n = N[s] = {}; F = {}
    for k in ("load", "scroll", "rgb"):
        for e in ("axe", "ibm", "hcs"):
            rows = [x for x in r[k][e]["rows"] if x[1] == "F"]; n[k, e] = len({(x[0], x[2]) for x in rows}); F[k, e] = {x[2] for x in rows if kind(e, x[0], x[3]) == "contrast"}; n["contrast", k, e] = len(F[k, e])
            n["other", k, e] = len({(kind(e, x[0], x[3]), x[2]) for x in rows if kind(e, x[0], x[3]) not in ("", "contrast")})
    for k in ("alfa", "alfa_fixed"): F[k] = {x[2] for x in r[k].get("rows", []) if x[0] == "r69" and x[1] == "F"}; n[k] = len(F[k])
    F["qw"] = {x[2] for x in r["qw"].get("rows", []) if x[0] == "QW-ACT-R37" and x[1] == "F"}; n["qw"] = len(F["qw"])
    q = {k: set(r["axe_rules"][k]) for k in "FPU"}; every = q["F"] | q["P"] | q["U"]; n["lh"] = round(100 * sum(W.get(x, 0) for x in every - q["F"]) / max(1, sum(W.get(x, 0) for x in every))); n["dom"] = r["census"]["dom"]
    low = {i["uid"] for i in r["items"] if i.get("ratio") is not None and i["ratio"] < i["thr"] and not i.get("disabled")}; got = {i["uid"] for i in r["items"] if i.get("ratio") is not None}; text = {i["uid"] for i in r["items"]}; below[s] = len(low)
    per[s] = dict(all=len(r["items"]), measured=len(got), below=len(low), **{f"{a} {w}": len(F[f] & g) for a, f in (("axe, as shipped", ("scroll", "axe")), ("axe, as rgb", ("rgb", "axe")), ("ibm, as shipped", ("scroll", "ibm")), ("ibm, as rgb", ("rgb", "ibm")), ("hcs, as shipped", ("scroll", "hcs")), ("hcs, as rgb", ("rgb", "hcs")), ("alfa, as shipped", "alfa"), ("alfa, unknown rules removed", "alfa_fixed"), ("qualweb, as shipped", "qw")) for w, g in (("elements", text), ("measured", got), ("below", low))})
D = table(SAMPLE); flow = json.load(open(f"{OUT}/full_{SET}_flow.json")); check("planned", len(D), flow["battles_planned"]); D = [d for d in D if d["id"] + "_a" in N and d["id"] + "_b" in N]; check("analysed", len(D), flow["battles_analysed"]); use = [d["id"] + x for d in D for x in ("_a", "_b")]
tot = lambda k: sum(per[s][k] for s in use); check("text", tot("all"), flow["text_elements"]); check("measured", tot("measured"), flow["measured"]); check("below", tot("below"), flow["below"]); check("prompts", len({d["prompt"] for d in D}), flow["prompts"])
for e in res("engines"):
    if e["says"] == "fails": [check((e["rule"], k), tot(f"{e['rule']} {k}"), e[k]) for k in ("elements", "measured", "below")]
sets = {"all": D}
if SET == "holdout": sets["new prompts"] = [d for d in D if d["prompt_in_main"] not in ("True", "true", "1")]
if len(sys.argv) > 5: old = {x["site"][:-2] for x in table(sys.argv[5]) if x["mode"] == "all"}; sets["all text not measured before"] = [d for d in D if d["id"] not in old]; sets["all text measured before"] = [d for d in D if d["id"] in old]
prim = "new prompts" if SET == "holdout" else "all text not measured before" if len(sys.argv) > 5 else "all"
side = lambda f, d: (f(d["id"] + "_b") > f(d["id"] + "_a")) - (f(d["id"] + "_b") < f(d["id"] + "_a")); c = lambda *k: (lambda s: N[s][k if len(k) > 1 else k[0]]); px = below.get
sh = lambda k, e: (lambda s: N[s]["other", "scroll", e] + N[s]["contrast", k, e])       # shared checks: only contrast changes with the notation
def mcnemar(a, b): n, k = a + b, min(a, b); return min(1., 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n) if n else 1.
def interval(d, v, B=2000):                                   # resample whole prompts
    g = {}; [g.setdefault(x["prompt"], []).append(y) for x, y in zip(d, v)]; g = [(sum(x), len(x)) for x in g.values()]; R = random.Random(11); m = []
    for _ in range(B): t = R.choices(g, k=len(g)); m.append(sum(x for x, _ in t) / sum(y for _, y in t))
    m.sort(); return m[int(.025 * B)], m[int(.975 * B)]
opp = lambda f, g: [side(f, d) * side(g, d) == -1 for d in Q]; same = lambda f, g: [side(f, d) == side(g, d) for d in Q]
Q = sets[prim]; T = {"IBM contradicts the pixels less often once it reads the colours": (opp(c("contrast", "scroll", "ibm"), px), opp(c("contrast", "rgb", "ibm"), px)), "HTML_CodeSniffer contradicts the pixels more often": (opp(c("contrast", "scroll", "hcs"), px), opp(c("contrast", "rgb", "hcs"), px)), "Alfa agrees with the pixels more often once it keeps the style sheet": (same(c("alfa"), px), same(c("alfa_fixed"), px))}
if SET == "holdout": T["IBM and HTML_CodeSniffer reverse more often once both read the colours"] = (opp(sh("scroll", "ibm"), sh("scroll", "hcs")), opp(sh("rgb", "ibm"), sh("rgb", "hcs"))); T["axe-core and IBM reverse less often"] = (opp(sh("scroll", "axe"), sh("scroll", "ibm")), opp(sh("rgb", "axe"), sh("rgb", "ibm")))
P = {}
for t in res("tests"):
    x, y = T[t["prediction"]]; a, b = sum(p and not q for p, q in zip(x, y)), sum(q and not p for p, q in zip(x, y)); P[t["prediction"]] = mcnemar(a, b); lo, hi = interval(Q, [int(q) - int(p) for p, q in zip(x, y)])
    [check((t["prediction"], k), m, t[k]) for k, m in (("n", len(Q)), ("before", sum(x)), ("after", sum(y)), ("only_before", a), ("only_after", b))]; check((t["prediction"], "p"), P[t["prediction"]], t["p"], 1e-7); check((t["prediction"], "lo"), lo, t["lo"], .006); check((t["prediction"], "hi"), hi, t["hi"], .006)
run = 0
for k, (name, p) in enumerate(sorted(P.items(), key=lambda z: z[1])): run = max(run, min(1., p * (len(P) - k))); check((name, "Holm"), run, next(t for t in res("tests") if t["prediction"] == name)["p_holm"], 1e-7)
pairs = {"engine: axe-core to IBM": c("load", "ibm"), "engine: axe-core to HTML_CodeSniffer": c("load", "hcs"), "score: axe-core count to failures per 100 elements": lambda s: N[s]["load", "axe"] / N[s]["dom"], "score: axe-core count to Lighthouse score": lambda s: -N[s]["lh"], "state: load to scrolled": c("scroll", "axe")}
for t in res("reversals"): Q = sets[t["battles"]]; v = opp(c("load", "axe"), pairs[t["contrast"]]); check((t["battles"], t["contrast"]), sum(v), t["reversed"]); check((t["battles"], t["contrast"], "n"), len(Q), t["n"]); lo, hi = interval(Q, v); check((t["contrast"], "lo"), lo, t["lo"], .008 if len(Q) > 500 else .02); check((t["contrast"], "hi"), hi, t["hi"], .008 if len(Q) > 500 else .02)
R = {"axe, as shipped": c("contrast", "scroll", "axe"), "axe, as rgb": c("contrast", "rgb", "axe"), "ibm, as shipped": c("contrast", "scroll", "ibm"), "ibm, as rgb": c("contrast", "rgb", "ibm"), "hcs, as shipped": c("contrast", "scroll", "hcs"), "hcs, as rgb": c("contrast", "rgb", "hcs"), "alfa, as shipped": c("alfa"), "alfa, unknown rules removed": c("alfa_fixed"), "qualweb, as shipped": c("qw")}
for t in res("battles"):
    if t["reference"] == "pixels, all text" and t["rule"] in R: Q = sets[t["battles"]]; check((t["battles"], t["rule"], "opposite"), sum(opp(R[t["rule"]], px)), t["opposite"]); check((t["battles"], t["rule"], "same"), sum(same(R[t["rule"]], px)), t["same"])
print(f"{SET}: {left} records left out, {len(D)} battles; {ok} of {ok + bad} values match"); sys.exit(bad > 0)
