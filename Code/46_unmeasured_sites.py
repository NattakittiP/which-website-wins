"""List every website of the full measurement that has no usable record yet, or that stalled in the run. Reads no result value.
Usage: python 46_unmeasured_sites.py <scratch folder> <results dir>   (run again after run_full.cmd has ended; it replaces the file)
excluded: built or measured without success and no attempt left. The locked analysis (30_full_analyse.py) drops the whole battle.
pending: can still be measured. A website that stalled and is measured later is NOT excluded; it stays in the list as 'measured'.
Blank pages and engine errors are found only by the analysis; see websites_left_out in full_<set>_flow.json."""
import sys, json, csv, re, pathlib
S, R = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
# No record when the run of 29 December 2026 stood still (last finished website 10:16, checked 13:56); in work or waiting at that time.
STALLED = {"019f5f7b-9cac-7101-986b-4255130d00c6_a", "019f5f7b-9cac-7101-986b-4255130d00c6_b", "019fafc5-69b6-7145-ba30-8195f050a035_a"}
# The worker process ran out of memory on every attempt, so no line was written (w*.log: twice in the long run, twice in the short run of 31 December 2026).
DIED = {"019f9ac9-4dab-7574-963e-7aeee331d0e7_a": 4}
def rows(f):
    for l in open(f, encoding="utf8"):
        try: yield json.loads(l)
        except ValueError: pass
clean = lambda e: re.sub(r"\s+", " ", re.sub(r"\x1b\[\d+m|[A-Z]:[/\\]\S+", "", str(e))).strip()[:160]
out = []
for name in ("main", "holdout"):
    for f in sorted((S / "build" / name).glob("build_*.jsonl")):
        out += [dict(set=name, site=r["site"], step="build", status="excluded", attempts=1, stalled="no", reason=clean(r["err"])) for r in rows(f) if not r["ok"]]
    good, bad = set(), {}
    for f in sorted((S / "full" / name).glob("w*.jsonl")):
        for r in rows(f): bad.setdefault(r["site"], []).append(clean(r["err"])) if r.get("err") else good.add(r["site"])
    built = {p.stem for p in (S / "build" / name / "dist").glob("*.html")}
    unknown = built - good - set(bad) - set(DIED) - STALLED
    if unknown: print(f"WARNING {name}: {len(unknown)} built websites have no record and no known reason:", *sorted(unknown)[:5])
    out += [dict(set=name, site=s, step="measurement", status="excluded", attempts=n, stalled="no", reason="the worker process ran out of memory (Node heap)") for s, n in DIED.items() if s in built - good]
    for s in sorted((set(bad) - good) | (STALLED & built)):
        n = len(bad.get(s, [])); out.append(dict(set=name, site=s, step="measurement", status="measured" if s in good else "excluded" if n >= 2 else "pending", attempts=n + (s in good), stalled="yes" if s in STALLED else "no", reason=bad.get(s, ["no record when the run stood still"])[-1]))
for r in out: r["battle"] = r["site"][:-2]
with open(R / "full_unmeasured_sites.csv", "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, ["set", "battle", "site", "step", "status", "attempts", "stalled", "reason"]); w.writeheader(); w.writerows(out)
for r in out: print(r["set"], r["site"], r["step"], r["status"], r["attempts"], "stalled" if r["stalled"] == "yes" else "", r["reason"][:70])
