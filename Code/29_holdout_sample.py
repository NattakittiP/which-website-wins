"""Held-out battles: eligible under every rule of 00_sample.py except the last one (both models among the 24 most frequent), so never built, audited or looked at before.
Usage: python 29_holdout_sample.py <preference.parquet> <build-package.json> <pilot.csv> <sample.csv> <out.csv>. Never reads the vote column."""
import sys, pathlib, pandas as pd
main, out = pd.read_csv(sys.argv[4]), sys.argv[5]; src = (pathlib.Path(__file__).parent / "00_sample.py").read_text(encoding="utf8"); head, tail = src.split("top = set(")
exec(head, globals())                                                        # the same rules, up to and including "not used in the pilot"
assert set(main.id) <= set(D.id) and len(D) == 2893; H = D[~D.id.isin(main.id)].drop(columns="deps").sort_values("id")
H["prompt_in_main"] = H.prompt.isin(main.prompt); H.to_csv(out, index=False)
print(len(H), "battles,", H.prompt.nunique(), "prompts,", int(H.prompt_in_main.sum()), "battles share a prompt with the main sample,", pd.concat([H.model_a, H.model_b]).nunique(), "models,", len(set(H.model_a) | set(H.model_b) - (set(main.model_a) | set(main.model_b))))
