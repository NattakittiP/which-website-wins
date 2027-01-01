"""Independent recount of the main numbers from the raw records, without importing rules.py or 05_analyse.py. Usage: python 08_verify.py <workdir> <sample.csv> <resultsdir>"""
import sys, json, glob, csv, collections, math
W, SAMPLE, R = sys.argv[1:4]
RULE = {"axe": {"image-alt": 1, "input-image-alt": 1, "label": 2, "select-name": 2, "button-name": 3, "input-button-name": 3, "link-name": 4, "color-contrast": 5}, "ibm": {"img_alt_valid": 1, "a_text_purpose": 4, "text_contrast_sufficient": 5}}
def chk(e, rule, tag):
    if e == "ibm" and rule == "input_label_exists": return 3 if tag == "BUTTON" else 2
    if e != "hcs": return RULE[e].get(rule, 0)
    for k, v in (("G18.Fail", 5), ("G145.Fail", 5), ("H30.2", 4), ("H91.A.NoContent", 4), ("1_1_1.H37", 1), ("1_1_1.H36", 1), ("H91.Button.Name", 3), ("H91.InputButton.Name", 3), ("H91.InputSubmit.Name", 3), ("H91.InputReset.Name", 3), ("1_3_1.F68", 2)):
        if k in rule: return v
    return 2 if "H91.Input" in rule and rule.endswith(".Name") or "H91.Select.Name" in rule or "H91.Textarea.Name" in rule else 0
rec = {}
for f in glob.glob(W + "/audit_*.jsonl"):
    for l in open(f, encoding="utf8"):
        r = json.loads(l); k = (r["site"], r["view"], r["scheme"], r["rep"]); assert k not in rec, ("duplicate record", k); rec[k] = r
def usable(r): return r is not None and "err" not in r and r["census"]["text"] > 0 and all("rows" in r.get(b, {}).get(e, {}) for b in (("load",) if r["rep"] else ("load", "scroll", "rgb")) for e in ("axe", "ibm", "hcs"))
def n(site, view="d", rep=0, state="load", e="axe", scope="native"):
    r = rec[(site, view, "light", rep)]; rows = [x for x in r[state if state != "rgb" else "scroll"][e]["rows"] if x[1] == "F"]
    if scope == "native": return len({(x[0], x[2]) for x in rows})
    out = {(chk(e, x[0], x[3]), x[2]) for x in rows}
    if state == "rgb": out = {q for q in out if q[0] != 5} | {(5, x[2]) for x in r["rgb"][e]["rows"] if x[1] == "F" and chk(e, x[0], x[3]) == 5}
    return len([q for q in out if q[0]])
B = [r["id"] for r in csv.DictReader(open(SAMPLE, encoding="utf8"))]; V = [b for b in B if all(usable(rec.get((f"{b}_{s}", v, "light", q))) for s in "ab" for v, q in (("d", 0), ("m", 0), ("d", 1)))]
def rev(p, q, dens=False):
    c = 0
    for b in V:
        x = n(b + "_b", **p) - n(b + "_a", **p); da, db = ((rec[(b + s, "d", "light", 0)]["census"]["dom"] if dens else 1) for s in ("_a", "_b")); y = n(b + "_b", **q) / db - n(b + "_a", **q) / da; c += x * y < 0
    return c
T = {r["contrast"]: r for r in csv.DictReader(open(R + "/site_decisions.csv", encoding="utf8"))}
want = {"repeat of the same protocol": rev({}, dict(rep=1)), "engine: axe to IBM": rev({}, dict(e="ibm")), "engine: axe to HTMLCS": rev({}, dict(e="hcs")), "viewport: 1280 to 390 px": rev({}, dict(view="m")), "score: count to density": rev({}, {}, True), "state: load to scrolled": rev({}, dict(state="scroll"))}
for a, b in (("axe", "ibm"), ("axe", "hcs"), ("ibm", "hcs")):
    for lab, kw in (("native rules", dict(state="scroll")), ("shared checks", dict(state="scroll", scope="shared")), ("shared, colours as rgb", dict(state="rgb", scope="shared"))): want[f"{a} vs {b}: {lab}"] = rev(dict(e=a, **kw), dict(e=b, **kw))
bad = 0
for k, v in want.items(): ok = v == int(T[k]["reversed"]) and len(V) == int(T[k]["n"]) and math.isclose(v / len(V), float(T[k]["rate"])); bad += not ok; print("PASS" if ok else "FAIL", k, v, T[k]["reversed"], len(V))
same = collections.Counter((e, collections.Counter((x[0], x[1]) for x in rec[(s, "d", "light", 0)]["load"][e]["rows"]) == collections.Counter((x[0], x[1]) for x in rec[(s, "d", "light", 1)]["load"][e]["rows"]), rec[(s, "d", "light", 0)]["order"] == rec[(s, "d", "light", 1)]["order"]) for b in V for s in (b + "_a", b + "_b") for e in ("axe", "ibm", "hcs"))
print("repeat loads, (engine, identical counts per rule, same engine order): sites", dict(sorted(same.items()))); print("axe contrast rows changed by the rgb rewrite: sites", sum({(x[1], x[2]) for x in r["rgb"]["axe"]["rows"]} != {(x[1], x[2]) for x in r["scroll"]["axe"]["rows"] if x[0] == "color-contrast"} for b in V for s in (b + "_a", b + "_b") for r in [rec[(s, "d", "light", 0)]]), "of", 2 * len(V))
print("tries", dict(collections.Counter(r.get("tries", 1) for r in rec.values())), "chrome", {r["chrome"] for r in rec.values()}); sys.exit(bool(bad))
