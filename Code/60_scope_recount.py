"""Second count of 59_scope_checks.py with plain Python, from the packed records. Shares no code with 59, 30 or rules.py.
Usage: python 60_scope_recount.py <records .jsonl.gz> <sample csv> <main|holdout> <folder with scope_<set>_*.csv> [census_sites.csv]
Counts must be equal. Interval limits come from another random generator, so they may differ by up to 0.006 (0.03 in groups of less than 300 battles)."""
import sys, csv, json, gzip, random, pathlib
SRC, SAMPLE, SET, OUT = sys.argv[1:5]; ok = bad = 0; table = lambda f: list(csv.DictReader(open(f, encoding="utf-8-sig"))); res = lambda k: table(f"{OUT}/scope_{SET}_{k}.csv")
def check(what, mine, theirs, tol=1e-9):
    global ok, bad; same = abs(float(mine) - float(theirs)) <= tol; ok += same; bad += not same
    if not same: print("DIFFERS", what, mine, theirs)
CONTRAST = {"axe": lambda r: r == "color-contrast", "ibm": lambda r: r == "text_contrast_sufficient", "hcs": lambda r: "1_4_3.G18.Fail" in r or "1_4_3.G145.Fail" in r}
NAMES = {"axe": {"image-alt", "input-image-alt", "label", "select-name", "button-name", "input-button-name", "link-name"}, "ibm": {"input_label_exists", "img_alt_valid", "a_text_purpose"}}
def other(e, r, tag):                                         # kind of the four checks on names
    if e == "axe": return {"image-alt": 1, "input-image-alt": 1, "label": 2, "select-name": 2, "button-name": 3, "input-button-name": 3, "link-name": 4}.get(r, 0)
    if e == "ibm": return {"img_alt_valid": 1, "a_text_purpose": 4, "input_label_exists": 3 if tag == "BUTTON" else 2}.get(r, 0)
    if CONTRAST["hcs"](r): return 0
    if "1_1_1.H30.2" in r or ".H91.A.NoContent" in r: return 4
    if "1_1_1.H37" in r or "1_1_1.H36" in r: return 1
    if ".H91." in r and ".Name" in r: t = r.split(".H91.")[1].split(".")[0]; return 3 if t in ("Button", "InputButton", "InputSubmit", "InputReset") else 2 if t.startswith("Input") or t in ("Select", "Textarea") else 2 if "1_3_1.F68" in r else 0
    return 2 if "1_3_1.F68" in r else 0
R = ["fixed reference", "without text hidden from assistive technology and pictographs", "also without text of 72 px and more", "only text that one of the three engines fails or sends to review", "both: only such text, without hidden text and pictographs", "worst pixels (5th percentile) below the limit", "even the best pixels (95th percentile) below the limit", "ratio below 3 for text of any size"]
site = {}
for line in gzip.open(SRC, "rt", encoding="utf8"):
    r = json.loads(line)
    if r.get("err") or any("rows" not in r[k][e] for k in ("load", "scroll", "rgb") for e in ("axe", "ibm", "hcs")) or r["census"]["text"] == 0: continue
    F, V = {}, set(); s = site[r["site"]] = dict(ref=dict.fromkeys(R, 0), text=max(1, r["own"]), el={x: [0] * 8 for x in R}, count={}, shared={}, spread=[0] * 7)
    for k in ("scroll", "rgb"):
        for e in ("axe", "ibm", "hcs"):
            rows = r[k][e]["rows"]; F[k, e] = {x[2] for x in rows if x[1] == "F" and CONTRAST[e](x[0])}; s["count"][e, k] = len(F[k, e]); s["shared"][e, k] = len(F[k, e]) + len({(other(e, x[0], x[3]), x[2]) for x in r["scroll"][e]["rows"] if x[1] == "F" and other(e, x[0], x[3])})
            if k == "scroll": V |= {x[2] for x in rows if x[1] in "FU" and (CONTRAST[e](x[0]) or (e == "hcs" and "1_4_3" in x[0]))}
    Q = {x[2] for x in r["qw"].get("rows", []) if x[0] == "QW-ACT-R37" and x[1] == "F"}; A, I, H = (F["scroll", e] for e in ("axe", "ibm", "hcs"))
    for i in r["items"]:
        if i.get("ratio") is None: continue
        u, c, t, off = i["uid"], i["ratio"], i["thr"], bool(i.get("disabled")); hid, pic = bool(i.get("ariaHidden")), bool(i.get("pictograph")); low = c < t and not off; big = i["px"] >= 72; d = hid or pic; f = u in A or u in I or u in H; v = u in V
        sp = s["spread"]; sp[0] += i["p05"] < t <= i["p95"]; sp[1] += 1; sp[2] += c < t and off; sp[3] += c < t; sp[4] += low and hid; sp[5] += low and pic; sp[6] += low and big
        for name, yes in zip(R, (low, low and not d, low and not d and not big, low and v, low and v and not d, i["p05"] < t and not off, i["p95"] < t and not off, low and c < 3)):
            if yes: s["ref"][name] += 1; e = s["el"][name]; [e.__setitem__(k, e[k] + z) for k, z in enumerate((1, u in A, u in I, u in H, u in Q, not f, not v, not f and v))]
    cols = [i.get("color") or "" for i in r["items"]]; s["out"] = sum(x[:3] != "rgb" for x in cols) / max(1, len(cols))
D = [d for d in table(SAMPLE) if d["id"] + "_a" in site and d["id"] + "_b" in site]
if SET == "holdout": P = [d for d in D if d["prompt_in_main"] not in ("True", "true", "1")]
else: old = {x["site"][:-2] for x in table(sys.argv[5]) if x["mode"] == "all"}; P = [d for d in D if d["id"] not in old]
side = lambda f, d: (f(site[d["id"] + "_b"]) > f(site[d["id"] + "_a"])) - (f(site[d["id"] + "_b"]) < f(site[d["id"] + "_a"]))
def interval(d, num, den, B=1000):                            # whole prompts drawn again
    g = {}; [g.setdefault(x["prompt"], []).append((y, z)) for x, y, z in zip(d, num, den)]; g = [tuple(map(sum, zip(*v))) for v in g.values()]; rnd = random.Random(11); m = []
    for _ in range(B): t = rnd.choices(g, k=len(g)); n = sum(z for _, z in t); m.append(sum(y for y, _ in t) / n if n else 0)
    m.sort(); return m[int(.025 * B)], m[int(.975 * B) - 1]
ST = {(e, k): [side(lambda s: s["count"][e, k], d) for d in P] for e in ("axe", "ibm", "hcs") for k in ("scroll", "rgb")}; one = [1] * len(P); Y = {n: [side(lambda s: s["ref"][n], d) for d in P] for n in R}
for t in res("references"):
    y, x1, x2 = Y[t["reference"]], ST[t["engine"], "scroll"], ST[t["engine"], "rgb"]; check("n", len(P), t["n"])
    for c, f in (("opposite_", lambda a, b: a * b == -1), ("same_", lambda a, b: a == b)):
        p, q = [f(a, b) for a, b in zip(x1, y)], [f(a, b) for a, b in zip(x2, y)]; lo, hi = interval(P, [int(b) - int(a) for a, b in zip(p, q)], one); w = (t["reference"], t["engine"], c)
        check(w, sum(p), t[c + "before"]); check(w, sum(q), t[c + "after"]); check(w, (sum(q) - sum(p)) / len(P), t[c + "change"]); check(w, lo, t[c + "lo"], .006); check(w, hi, t[c + "hi"], .006)
WHAT = ["failed by axe as shipped", "failed by ibm as shipped", "failed by hcs as shipped", "failed by qualweb as shipped", "failed by none of the three", "neither failed nor sent to review by the three", "not failed, sent to review by at least one of the three"]; sites = [(d, site[d["id"] + x]) for d in D for x in ("_a", "_b")]
for t in res("elements"):
    k = WHAT.index(t["what"]) + 1; v = [s["el"][t["reference"]] for _, s in sites]; n = sum(x[0] for x in v); check((t["reference"], "elements"), n, t["elements"]); check((t["reference"], t["what"]), sum(x[k] for x in v), t["k"]); check((t["reference"], t["what"], "share"), sum(x[k] for x in v) / n, t["share"])
    lo, hi = interval([d for d, _ in sites], [x[k] for x in v], [x[0] for x in v], 1500); check((t["reference"], t["what"], "lo"), lo, t["lo"], .012); check((t["reference"], t["what"], "hi"), hi, t["hi"], .012)
a = Y["fixed reference"]; b = [side(lambda s: s["ref"]["fixed reference"] / s["text"], d) for d in P]; both = [x == y != 0 for x, y in zip(a, b)]
for t in res("number_and_share"):
    p, q = ([x * y == -1 and z for x, y, z in zip(ST[t["engine"], k], a, both)] for k in ("scroll", "rgb")); lo, hi = interval(P, [int(y) - int(x) for x, y in zip(p, q)], both)
    for k, m, tol in (("same_winner", sum(both), 0), ("other_winner", sum(x * y == -1 for x, y in zip(a, b)), 0), ("opposite_before", sum(p), 0), ("opposite_after", sum(q), 0), ("change", (sum(q) - sum(p)) / sum(both), 1e-9), ("lo", lo, .006), ("hi", hi, .006)): check((t["engine"], k), m, t[k], tol)
most = [max(site[d["id"] + "_a"]["out"], site[d["id"] + "_b"]["out"]) for d in P]; SH = {(e, k): [side(lambda s: s["shared"][e, k], d) for d in P] for e in ("axe", "ibm", "hcs") for k in ("scroll", "rgb")}
for t in res("colour_share"):
    m = [{"none": x == 0, "less than half": 0 < x < .5, "half or more": x >= .5}[t["text_outside_rgb"]] for x in most]; p, q = ([x * y == -1 and z for x, y, z in zip(SH[t["first"], k], SH[t["second"], k], m)] for k in ("scroll", "rgb")); lo, hi = interval(P, [int(y) - int(x) for x, y in zip(p, q)], m); w = (t["text_outside_rgb"], t["first"], t["second"])
    for k, v, tol in (("n", sum(m), 0), ("before", sum(p), 0), ("after", sum(q), 0), ("change", (sum(q) - sum(p)) / sum(m), 1e-9), ("lo", lo, .006 if sum(m) > 300 else .03), ("hi", hi, .006 if sum(m) > 300 else .03)): check((*w, k), v, t[k], tol)
z = [sum(s["spread"][k] for _, s in sites) for k in range(7)]; low = z[3] - z[2]
for t, (k, n) in zip(res("pixel_spread"), ((z[0], z[1]), (z[2], z[3]), (z[4], low), (z[5], low), (z[6], low))): check(t["what"], k, t["k"]); check(t["what"], n, t["n"])
print(f"{SET}: {len(D)} battles, {len(P)} compared; {ok} of {ok + bad} values match"); sys.exit(bad > 0)
