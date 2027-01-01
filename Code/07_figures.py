"""Print figures (ACM sigconf widths 3.33 and 7.0 in, vector PDF + 300 dpi PNG). Usage: python 07_figures.py <resultsdir> <figdir>. Reads result files only."""
import sys, json, pathlib, numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R, F = map(pathlib.Path, sys.argv[1:3]); F.mkdir(exist_ok=True, parents=True)
INK, SUB, GRID = "#191919", "#555555", "#dddddd"; ENG = {"axe": ("axe-core", "#1f6fd0", "o"), "ibm": ("IBM", "#c4500f", "s"), "hcs": ("HTML_CodeSniffer", "#0a7f66", "D")}
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 8, "axes.edgecolor": SUB, "axes.linewidth": .6, "axes.spines.top": False, "axes.spines.right": False, "xtick.color": SUB, "ytick.color": INK, "text.color": INK, "axes.labelcolor": INK, "pdf.fonttype": 42, "mathtext.fontset": "stix", "hatch.linewidth": .9})
def save(f, n): f.savefig(F / f"{n}.pdf"); f.savefig(F / f"{n}.png", dpi=300); plt.close(f)
SHIP, RGB, MAIN, NEW = "#2a6fd0", "#d95f1a", "#6a4fc4", "#12876f"   # colours as shipped / as rgb, main sample / new websites; the same meaning in every figure that uses them
HATCH = {c: dict(hatch="/////", edgecolor="white", lw=0) for c in (RGB, NEW)}   # the second bar of a pair also differs by pattern, so colour is not the only cue
def contrast(c, d):
    l = [sum(w * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for w, v in zip((.2126, .7152, .0722), matplotlib.colors.to_rgb(x))) + .05 for x in (c, d)]; return max(l) / min(l)
def key(ax, pairs, **k): ax.legend([plt.Rectangle((0, 0), 1, 1, **{"facecolor": c, **HATCH.get(c, {})}) for c, _ in pairs], [t for _, t in pairs], frameon=False, fontsize=7.5, handlelength=1.3, handletextpad=.4, columnspacing=1.1, borderaxespad=0, **k)
T = pd.read_csv(R / "site_decisions.csv").set_index("contrast"); H = pd.read_csv(R / "full_holdout_reversals.csv").query("battles == 'new prompts'").set_index("contrast"); C = pd.read_csv(R / "full_holdout_shared_rates.csv").set_index(["first", "second", "colours"])
assert T.loc["repeat of the same protocol", "reversed"] == 0   # so the plain rate of the main sample is also its excess over a repeat

# Fig. 1 (full width): a) one change at a time in both samples, b) engine pairs on the shared checks, before and after the colour rewrite
f, (a, b) = plt.subplots(1, 2, figsize=(7.0, 3.0), gridspec_kw=dict(width_ratios=[1, 1.42], left=.142, right=.995, top=.87, bottom=.135, wspace=.22))
rows = [("Engine: IBM", "engine: axe to IBM", "engine: axe-core to IBM"), ("Engine: HTML_CS", "engine: axe to HTMLCS", "engine: axe-core to HTML_CodeSniffer"), ("Score: Lighthouse\nweights", None, "score: axe-core count to Lighthouse score"), ("Score: failures per\n100 elements", "score: count to density", "score: axe-core count to failures per 100 elements"), ("Viewport: 390 px", "viewport: 1280 to 390 px", None), ("State: scrolled", "state: load to scrolled", "state: load to scrolled")]
for i, (_, m, h) in enumerate(rows):
    bars = ([(MAIN, *T.loc[m, ["rate", "rate_lo", "rate_hi"]])] if m else []) + ([(NEW, *H.loc[h, ["rate", "lo", "hi"]])] if h else [])
    for j, (c, v, lo, hi) in enumerate(bars):
        y = i + (j - (len(bars) - 1) / 2) * .4; a.barh(y, 100 * v, height=.36, color=c, **HATCH.get(c, {})); a.errorbar(100 * v, y, xerr=[[100 * (v - lo)], [100 * (hi - v)]], color=INK, lw=.9, capsize=2); a.text(100 * hi + .6, y, f"{100 * v:.1f}", va="center", fontsize=7.5)
a.set_yticks(range(len(rows)), [r[0] for r in rows], fontsize=8); a.set_ylim(len(rows) - .45, -.55); a.set_xlim(0, 31); a.axvline(0, color=SUB, lw=.8); a.set_xlabel("Battles reversed (%)"); a.grid(axis="x", color=GRID, lw=.5); a.set_axisbelow(True); a.tick_params(length=0)
f.text(.005, .96, "a) One change from the reference protocol", fontsize=8.5); key(a, [(MAIN, f"Main sample (n = {int(T.n.iloc[0]):,})"), (NEW, f"New websites (n = {int(H.n.iloc[0]):,})")], ncol=2, loc="lower left", bbox_to_anchor=(.008, .888), bbox_transform=f.transFigure)
pairs, top = [("axe", "ibm", "axe-core vs IBM"), ("axe", "hcs", "axe-core vs HTML_CS"), ("ibm", "hcs", "IBM vs HTML_CS")], 0
for i, (e, g, name) in enumerate(pairs):
    for s, sample in enumerate(("Main", "New")):
        x0 = i * 2.3 + s
        for j, (arm, old, c) in enumerate((("as shipped", "shared checks", SHIP), ("as rgb", "shared, colours as rgb", RGB))):
            v, lo, hi = T.loc[f"{e} vs {g}: {old}", ["rate", "rate_lo", "rate_hi"]] if s == 0 else C.loc[(e, g, arm), ["rate", "lo", "hi"]]
            x = x0 + (j - .5) * .42; b.bar(x, 100 * v, width=.38, color=c, **HATCH.get(c, {})); b.errorbar(x, 100 * v, yerr=[[100 * (v - lo)], [100 * (hi - v)]], color=INK, lw=.9, capsize=2); b.text(x, 100 * hi + .4, f"{100 * v:.1f}", ha="center", fontsize=7.5); top = max(top, hi)
        b.text(x0, -.045, sample, transform=b.get_xaxis_transform(), ha="center", va="center", fontsize=7.5, color=SUB)
    b.text(i * 2.3 + .5, -.115, name, transform=b.get_xaxis_transform(), ha="center", va="center", fontsize=8)
b.set_xticks([]); b.set_xlim(-.55, 6.15); b.set_ylim(0, 100 * top + 1.8); b.set_yticks(range(0, 21, 5)); b.set_ylabel("Battles reversed (%)"); b.grid(axis="y", color=GRID, lw=.5); b.set_axisbelow(True); b.tick_params(length=0)
f.text(.495, .96, "b) Engine pairs on five shared checks", fontsize=8.5); key(b, [(SHIP, "Colours as shipped"), (RGB, "Colours as rgb")], ncol=2, loc="lower left", bbox_to_anchor=(.498, .888), bbox_transform=f.transFigure); save(f, "fig1_reversals")

# Fig. 2 (one column): contrast failures found on identical pages, before and after the colour rewrite
E = pd.read_csv(R / "contrast_by_site.csv"); rng = np.random.default_rng(1); f, ax = plt.subplots(figsize=(3.33, 2.3)); f.subplots_adjust(left=.13, right=.76, top=.96, bottom=.13); ends = []
for e, (name, c, mk) in ENG.items():
    y, lo, hi = [], [], []
    for arm in ("scroll", "rgb"):
        g = E[E.arm == arm]; v, t = g[e].values, g.text.values; w = rng.integers(0, len(g), (2000, len(g))); q = 100 * v[w].sum(1) / t[w].sum(1); y.append(100 * v.sum() / t.sum()); lo.append(np.percentile(q, 2.5)); hi.append(np.percentile(q, 97.5))
    o = {"axe": -.03, "ibm": 0, "hcs": .03}[e]; assert contrast(c, "white") >= 3; ax.errorbar([o, 1 + o], y, yerr=[np.subtract(y, lo), np.subtract(hi, y)], color=c, marker=mk, ms=5.5, lw=2, capsize=2.5, elinewidth=1, mec="white", mew=.6); ax.text(-.08, y[0] + {"axe": 0, "ibm": -.42, "hcs": .42}[e], f"{y[0]:.1f}", ha="right", va="center", fontsize=7.5); ends.append([y[1], name, c])
ends.sort(); gap = .075 * ax.get_ylim()[1]; pos = [ends[0][0]]
for q in ends[1:]: pos.append(max(q[0], pos[-1] + gap))
for (v, name, c), yy in zip(ends, pos): ax.text(1.09, yy, f"{v:.1f} {name.replace('HTML_CodeSniffer', 'HTML_CS')}", va="center", fontsize=7.5)
ax.set_xlim(-.25, 1.08); ax.set_ylim(0); ax.set_xticks([0, 1], ["As shipped", "Colours as rgb"]); ax.set_ylabel("Contrast failures per 100 text elements"); ax.grid(axis="y", color=GRID, lw=.5); ax.tick_params(length=0); save(f, "fig2_colour_syntax")

# Fig. 3 (one column): engines against the rendered pixels of all visible text, new websites. a) low-contrast text found, b) choices
X = pd.read_csv(R / "full_holdout_engines.csv").query("says == 'fails'").set_index("rule"); Y = pd.read_csv(R / "full_holdout_battles.csv").query("battles == 'new prompts' and reference == 'pixels, all text'").set_index("rule"); low = json.load(open(R / "full_holdout_flow.json"))["below"]; n = int(Y.n.iloc[0]); short = {"axe": "axe-core", "ibm": "IBM", "hcs": "HTML_CS"}
f, (a, b) = plt.subplots(2, 1, figsize=(3.33, 4.0), gridspec_kw=dict(height_ratios=[1, 1.08], left=.298, right=.965, top=.885, bottom=.012, hspace=.5)); SAME, TIE, OPP = "#3d3d3d", "#dddddd", "#c23b6e"
for i, e in enumerate(short):
    for j, (arm, c) in enumerate((("as shipped", SHIP), ("as rgb", RGB))):
        q, y = X.loc[f"{e}, {arm}"], i + (j - .5) * .4; v, lo, hi = q[["of_all_below", "of_all_below_lo", "of_all_below_hi"]]; assert round(q.below / low, 12) == round(v, 12); a.barh(y, 100 * v, height=.36, color=c, **HATCH.get(c, {})); a.errorbar(100 * v, y, xerr=[[100 * (v - lo)], [100 * (hi - v)]], color=INK, lw=.9, capsize=2); a.text(100 * hi + 1.5, y, f"{100 * v:.1f}", va="center", fontsize=7.5)
a.set_yticks(range(3), short.values()); a.set_ylim(2.5, -.5); a.set_xlim(0, 100); a.set_xticks(range(0, 101, 25)); a.axvline(0, color=SUB, lw=.8); a.grid(axis="x", color=GRID, lw=.5); a.set_axisbelow(True); a.tick_params(length=0)
f.text(.012, .968, f"a) Low-contrast text found (% of {low:,} elements)", fontsize=8.5); key(a, [(SHIP, "Colours as shipped"), (RGB, "Colours as rgb")], ncol=2, loc="lower left", bbox_to_anchor=(.015, .905), bbox_transform=f.transFigure); pos, names = [], []
for i, e in enumerate(short):
    for j, arm in enumerate(("as shipped", "as rgb")):
        q, y, x = Y.loc[f"{e}, {arm}"], i * 2.3 + j, 0; parts = [(q.same, SAME, "white"), (q.rule_ties_only + q.reference_ties_only, TIE, INK), (q.opposite, OPP, "white")]; assert sum(p[0] for p in parts) == n
        for v, c, ink in parts: b.barh(y, 100 * v / n, left=x, height=.8, color=c, edgecolor="white", lw=1.2); x += 100 * v / n; b.text(x - 50 * v / n, y, f"{100 * v / n:.1f}", ha="center", va="center", fontsize=7.5, color=ink)
        pos.append(y); names.append(f"{short[e]}, {arm[3:]}")
b.set_yticks(pos, names, fontsize=7.5); b.set_ylim(max(pos) + .5, min(pos) - .5); b.set_xlim(0, 100); b.set_xticks([]); b.tick_params(length=0); [s.set_visible(False) for s in b.spines.values()]
b.text(-.429, 1.17, f"b) Choices against the pixels (% of {n:,} battles)", transform=b.transAxes, fontsize=8.5); key(b, [(SAME, "Same"), (TIE, "Only one is a tie"), (OPP, "Opposite")], ncol=3, loc="lower left", bbox_to_anchor=(-.424, 1.025)); save(f, "fig3_pixel_reference")

# Fig. 4 (one column): rank of every model under each protocol
M = pd.read_csv(R / "model_strengths.csv", index_col=0); cols = {"reference": "axe-core (ref.)", "repeat": "Repeat", "viewport: 1280 to 390 px": "390 px", "score: count to density": "Per 100 elements", "engine: axe to IBM": "IBM", "engine: axe to HTMLCS": "HTML_CS", "axe, colours as rgb": "axe-core, rgb", "IBM, colours as rgb": "IBM, rgb", "HTMLCS, colours as rgb": "HTML_CS, rgb"}
K = M[list(cols)].rank(ascending=False).astype(int).sort_values("reference"); f, ax = plt.subplots(figsize=(3.33, 4.5)); f.subplots_adjust(left=.36, right=.995, top=.815, bottom=.01); from matplotlib.colors import LinearSegmentedColormap as LC
im = ax.imshow(K.values, cmap=LC.from_list("s", ["#0b3d78", "#5e9fe8", "#eef4fc"]), aspect="auto"); cell = lambda v: im.cmap(im.norm(v)); ink = {v: max(("white", "black"), key=lambda t: contrast(t, cell(v))) for v in range(1, len(K) + 1)}; assert min(contrast(t, cell(v)) for v, t in ink.items()) >= 4.5
[ax.text(j, i, K.values[i, j], ha="center", va="center", fontsize=7, color=ink[K.values[i, j]]) for i in range(len(K)) for j in range(len(cols))]
ax.set_yticks(range(len(K)), [m.replace("-webdev", "") for m in K.index], fontsize=7); ax.set_xticks(range(len(cols)), cols.values(), fontsize=7.5, rotation=90); ax.xaxis.tick_top(); ax.tick_params(length=0); [ax.axvline(x, color="white", lw=2.5) for x in (3.5, 5.5)]; [s.set_visible(False) for s in ax.spines.values()]
ax.set_xticks(np.arange(-.5, len(cols)), minor=True); ax.set_yticks(np.arange(-.5, len(K)), minor=True); ax.grid(which="minor", color="white", lw=.8); ax.tick_params(which="minor", length=0); save(f, "fig4_model_ranks")
