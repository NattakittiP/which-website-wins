"""Site list of the census: every analysed site, 100 random battles in mode "all". Usage: python 16_census_sites.py <sample.csv> <contrast_by_site.csv> <out.csv>"""
import sys, numpy as np, pandas as pd
ok = set(pd.read_csv(sys.argv[2]).site); D = pd.read_csv(sys.argv[1]); D = D[(D.id + "_a").isin(ok) & (D.id + "_b").isin(ok)]; rng = np.random.default_rng(20270616)
pick = set(rng.choice(sorted(D.id), 100, replace=False)); S = [(f"{i}_{x}", "all" if i in pick else "union") for i in D.id for x in "ab"]; assert len(S) == len(ok) == 1640
pd.DataFrame([S[k] for k in rng.permutation(len(S))], columns=["site", "mode"]).to_csv(sys.argv[3], index=False)
