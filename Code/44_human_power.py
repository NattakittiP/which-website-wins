"""Power of the primary test in the check by people. Uses the plan and which texts lie close to the limit; no answer is read.
Usage: python 44_human_power.py <Results dir>   -> human_power.csv
Same interval as Code/37_human_check.py. People differ with a standard deviation of 0.05, texts with 0.10."""
import pathlib, sys
import numpy as np, pandas as pd

R = pathlib.Path(sys.argv[1])
STUDIES, DRAWS = 2000, 5000
plan = pd.read_csv(R / "human_plan.csv").query("repeat == 0")
near = pd.read_csv(R / "human_key.csv", usecols=["id", "near"]).set_index("id").near


def draws(g, codes):
    """How often each answer counts in each draw when its raters (or texts) are drawn again."""
    k = codes.max() + 1
    return g.multinomial(k, np.full(k, 1 / k), size=DRAWS)[:, codes]


rows = []
for raters in (10, 8):
    x = plan[plan.rater.isin([f"R{i + 1}" for i in range(raters)]) & ~plan.id.map(near)]
    who, text = pd.factorize(x.rater)[0], pd.factorize(x.id)[0]
    g = np.random.default_rng(20270616 + 2)
    w = (draws(g, who) * draws(g, text)).astype(float)
    for share in (0.90, 0.85, 0.80, 0.75):
        g = np.random.default_rng(1)
        p = share + g.normal(0, 0.05, (STUDIES, raters))[:, who] + g.normal(0, 0.10, (STUDIES, text.max() + 1))[:, text]
        hit = (g.random(p.shape) < p).astype(float).T
        low = np.percentile(w @ hit / w.sum(1, keepdims=True), 2.5, axis=0)
        rows.append(dict(raters=raters, answers=len(x), texts=text.max() + 1, true_share=share, supported=(low > 0.75).mean()))
T = pd.DataFrame(rows)
T.to_csv(R / "human_power.csv", index=False)
print(T.to_string(index=False))
