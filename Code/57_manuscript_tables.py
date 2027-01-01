"""LaTeX tables of the paper, written from the result files. Usage: python 57_manuscript_tables.py <resultsdir> <outdir>.
Four decimals, half to even, from the full-precision value. Reads result files only; main.tex holds captions and labels."""
import sys, json, pathlib, decimal, pandas as pd
R, O = map(pathlib.Path, sys.argv[1:3]); O.mkdir(parents=True, exist_ok=True)

def d4(x): return str(decimal.Decimal(repr(float(x))).quantize(decimal.Decimal("0.0001"), decimal.ROUND_HALF_EVEN)).replace("-", "$-$")
def ci(v, lo, hi): return f"{d4(v)} [{d4(lo)}, {d4(hi)}]"
def pv(p): return "$<$ 0.0001" if p < .0001 else d4(p)
LEFT = r">{\raggedright\arraybackslash}p"
def c(n): return f"{int(n):,}"
def csv(n): return pd.read_csv(R / n)
def flow(n): return json.load(open(R / n, encoding="utf-8"))
def table(name, spec, head, rows):
    assert all(len(r) == len(head) for r in rows), name
    body = [" & ".join(head) + r" \\", r"\midrule"] + [" & ".join(r) + r" \\" for r in rows]
    (O / f"{name}.tex").write_text("% Written by Code/57_manuscript_tables.py from Results/. Do not edit by hand.\n\\begin{tabular}{" + spec + "}\n\\toprule\n" + "\n".join(body) + "\n\\bottomrule\n\\end{tabular}\n", encoding="utf-8")

# Table 1: factors, levels and the number of battles at each stage
S = csv("sample_flow.csv").set_index("step").battles; F, M, H = flow("flow.json"), flow("full_main_flow.json"), flow("full_holdout_flow.json"); HS = csv("holdout_sample.csv")
MT, HT = csv("full_main_tests.csv"), csv("full_holdout_tests.csv"); steps = list(S.items()); assert steps[-1][1] == F["battles_planned"] == M["battles_planned"]
new_prompts = int((~HS.prompt_in_main).sum())
both = lambda t, v: (t, c(v), c(v))
table("protocol", f"@{{}}{LEFT}{{1.10in}}{LEFT}{{1.02in}}{LEFT}{{0.88in}}@{{}}", ["Item", "Main sample", "New websites"], [
    ("Engine, all rules", "axe-core (ref.), IBM, HTML\\_CodeSniffer", "the same"),
    ("Score", "failures (ref.), per 100 elements, Lighthouse weights", "the same"),
    ("Viewport", "1280 px (ref.), 390 px", "1280 px"),
    ("Page state", "after load (ref.), scrolled", "the same"),
    ("Colours", "as shipped (ref.), as rgb", "the same"),
    ("Engines, contrast only", "also Alfa, QualWeb", "the same"),
    both("Battles in the dataset", steps[0][1]), both("Document type", steps[1][1]), both("Both models named", steps[2][1]), both("Two different models", steps[3][1]),
    both("Pinned dependencies", steps[4][1]), both("Not in the pilot", steps[5][1]),
    ("Sampled", c(steps[6][1]), c(H["battles_planned"])), ("Sampled, new prompt", "none", c(new_prompts)),
    ("Analysed, three engines", f"{c(F['battles_valid'])} ({c(2 * F['battles_valid'])} sites)", "not run"),
    ("Analysed, five engines and all text", f"{c(M['battles_analysed'])} ({c(M['websites'])} sites)", f"{c(H['battles_analysed'])} ({c(H['websites'])} sites)"),
    ("Used for predictions", c(MT.n.iloc[0]), c(HT.n.iloc[0]))])

# Table 2: decisions changed by one change
T = csv("site_decisions.csv").set_index("contrast"); N = csv("full_holdout_reversals.csv").query("battles == 'new prompts'").set_index("contrast"); MR = csv("full_main_reversals.csv").query("battles == 'all'").set_index("contrast"); L = csv("reload_decisions.csv").query("engine == 'axe-core'").set_index(["first", "second"])
NM = "not measured"
def old(k): q = T.loc[k]; return [f"{c(q.reversed)} of {c(q.n)}", ci(q["rate"], q.rate_lo, q.rate_hi), ci(q.excess, q.excess_lo, q.excess_hi), ci(q.extra_failures, q.extra_lo, q.extra_hi)]
def new(k): q = N.loc[k]; return [f"{c(q.reversed)} of {c(q.n)}", ci(q["rate"], q.lo, q.hi)]
lw = MR.loc["score: axe-core count to Lighthouse score"]; rep, rel = L.loc[("ref", "repeat")], L.loc[("new0", "new1")]
table("changes", "@{}lllllll@{}", ["Change", "Reversed, main", "Rate, main", "Excess, main", "Extra failures, main", "Reversed, new", "Rate, new"], [
    ["Engine: IBM", *old("engine: axe to IBM"), *new("engine: axe-core to IBM")],
    ["Engine: HTML\\_CodeSniffer", *old("engine: axe to HTMLCS"), *new("engine: axe-core to HTML_CodeSniffer")],
    ["Score: per 100 elements", *old("score: count to density"), *new("score: axe-core count to failures per 100 elements")],
    ["Score: Lighthouse weights", f"{c(lw.reversed)} of {c(lw.n)}", ci(lw["rate"], lw.lo, lw.hi), NM, NM, *new("score: axe-core count to Lighthouse score")],
    ["Viewport: 390 px", *old("viewport: 1280 to 390 px"), NM, NM],
    ["State: scrolled", *old("state: load to scrolled"), *new("state: load to scrolled")],
    ["Identical repeat", f"{c(rep.reversed)} of {c(rep.n)}", ci(rep["rate"], rep.exact_lo, rep.exact_hi), "baseline", old("repeat of the same protocol")[3], NM, NM],
    ["Two reloads, one against the other", f"{c(rel.reversed)} of {c(rel.n)}", ci(rel["rate"], rel.exact_lo, rel.exact_hi), NM, NM, NM, NM]])

# Table 3: contrast reports of five engines
X = csv("full_holdout_engines.csv").query("says == 'fails'").set_index("rule"); Y = csv("full_holdout_battles.csv").query("battles == 'new prompts' and reference == 'pixels, all text'").set_index("rule")
names = [("axe-core, as shipped", "axe, as shipped"), ("axe-core, as rgb", "axe, as rgb"), ("IBM, as shipped", "ibm, as shipped"), ("IBM, as rgb", "ibm, as rgb"), ("HTML\\_CodeSniffer, as shipped", "hcs, as shipped"), ("HTML\\_CodeSniffer, as rgb", "hcs, as rgb"), ("Alfa, as shipped", "alfa, as shipped"), ("Alfa, unknown rules deleted", "alfa, unknown rules removed"), ("QualWeb, as shipped", "qualweb, as shipped")]
rate = [k for k in Y.columns if k.startswith("opposite")]; opp, lo, hi = rate[1:4]; assert abs(Y[opp] - Y.opposite / Y.n).max() < 1e-12
table("engines", "@{}lrllrl@{}", ["Engine and colours", "Failures", "Supported", "Found", "Same", "Opposite, with rate"], [
    [t, c(X.loc[k, "elements"]), ci(*X.loc[k, ["share_below", "share_below_lo", "share_below_hi"]]), ci(*X.loc[k, ["of_all_below", "of_all_below_lo", "of_all_below_hi"]]), c(Y.loc[k, "same"]), f"{c(Y.loc[k, 'opposite'])} ({ci(*Y.loc[k, [opp, lo, hi]])})"] for t, k in names])

# Table 4: nine predictions
P, U, K = HT.set_index("prediction"), csv("public_tests.csv"), csv("human_results.csv").set_index("measure"); yes = lambda b: "yes" if b else "no"
def row(t, unit, k): q = P.loc[k]; return [t, unit, f"{c(q.before)} before, {c(q.after)} after", ci(q.change, q.lo, q.hi), pv(q.p_holm), yes(q.supported)]
def pub(t, i): q = U.iloc[i]; return [t, f"{c(q.pages)} public pages", f"{c(q.more)} more, {c(q.fewer)} fewer, {c(q.same)} as many", "none", pv(q.p_holm), yes(q.supported)]
h = K.loc["same side as the pixels, primary: at least 10% from the limit"]; B = "1,766 battles"; assert set(P.n) == {1766}
table("predictions", f"@{{}}{LEFT}{{2.35in}}lllll@{{}}", ["Prediction", "Units", "Counts", "Change or share", "$p$ (Holm)", "Supported"], [
    row("With colours as rgb, IBM and HTML\\_CodeSniffer reverse more often", B, "IBM and HTML_CodeSniffer reverse more often once both read the colours"),
    row("With colours as rgb, axe-core and IBM reverse less often", B, "axe-core and IBM reverse less often"),
    row("With unknown rules deleted, Alfa has the outcome of the pixels more often", B, "Alfa agrees with the pixels more often once it keeps the style sheet"),
    row("With colours as rgb, IBM is opposite to the pixels less often", B, "IBM contradicts the pixels less often once it reads the colours"),
    row("With colours as rgb, HTML\\_CodeSniffer is opposite to the pixels more often", B, "HTML_CodeSniffer contradicts the pixels more often"),
    pub("With colours as rgb, IBM reports more contrast failures", 0), pub("With colours as rgb, HTML\\_CodeSniffer reports more contrast failures", 1), pub("With colours as rgb, IBM finds more of the low-contrast text", 2),
    ["People name the same side of the limit as the pixels (lower end above 0.75)", "208 answers", f"{c(h.k)} of {c(h.n)}", ci(h.value, h.lo, h.hi), "none", "yes"]]); assert h.n == 208 and h.lo > .75

# Appendix: the data behind Figures 1, 3 and 4
C = csv("full_holdout_shared_rates.csv").set_index(["first", "second", "colours"]); E = {"axe": "axe-core", "ibm": "IBM", "hcs": "HTML\\_CodeSniffer"}; rows = []
for t, a, b in [("Engine: IBM", "engine: axe to IBM", "engine: axe-core to IBM"), ("Engine: HTML\\_CodeSniffer", "engine: axe to HTMLCS", "engine: axe-core to HTML_CodeSniffer"), ("Score: Lighthouse weights", None, "score: axe-core count to Lighthouse score"), ("Score: per 100 elements", "score: count to density", "score: axe-core count to failures per 100 elements"), ("Viewport: 390 px", "viewport: 1280 to 390 px", None), ("State: scrolled", "state: load to scrolled", "state: load to scrolled")]:
    rows.append(["a", t, *(old(a)[:2] if a else ["not shown"] * 2), *(new(b) if b else [NM] * 2)])
for x, y in (("axe", "ibm"), ("axe", "hcs"), ("ibm", "hcs")):
    for arm, k in (("as shipped", "shared checks"), ("as rgb", "shared, colours as rgb")):
        q = C.loc[(x, y, arm)]; rows.append(["b", f"{E[x]} and {E[y]}, {arm}", *old(f"{x} vs {y}: {k}")[:2], f"{c(q.reversed)} of {c(q.n)}", ci(q["rate"], q.lo, q.hi)])
table("fig1_data", "@{}llllll@{}", ["Part", "Comparison", "Reversed, main", "Rate, main", "Reversed, new", "Rate, new"], rows)
table("fig3_data", "@{}llrrr@{}", ["Engine and colours", "Share failed (part a)", "Same", "One tie", "Opposite"], [[t, ci(*X.loc[k, ["of_all_below", "of_all_below_lo", "of_all_below_hi"]]), c(Y.loc[k, "same"]), c(Y.loc[k, "rule_ties_only"] + Y.loc[k, "reference_ties_only"]), c(Y.loc[k, "opposite"])] for t, k in names[:6]])
V = pd.read_csv(R / "model_strengths.csv", index_col=0); cols = {"reference": "axe-core (ref.)", "repeat": "Repeat", "viewport: 1280 to 390 px": "390 px", "score: count to density": "Per 100", "engine: axe to IBM": "IBM", "engine: axe to HTMLCS": "HTML\\_CS", "axe, colours as rgb": "axe-core, rgb", "IBM, colours as rgb": "IBM, rgb", "HTMLCS, colours as rgb": "HTML\\_CS, rgb"}
Z = V[list(cols)].rank(ascending=False).astype(int).sort_values("reference"); assert len(Z) == 24
table("fig4_data", "@{}l" + "r" * 9 + "@{}", ["Model", *cols.values()], [[m.replace("-webdev", "").replace("_", "\\_"), *map(str, r)] for m, r in zip(Z.index, Z.values)])
print("7 files written to", O)
