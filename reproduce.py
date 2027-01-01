"""Repeats the analyses from the packed records and compares every file they write with the stored one.
Usage: python reproduce.py            all steps
       python reproduce.py 30 47 59   only the scripts with these numbers
Each step runs in its own copy below work/, so Code/ and Results/ are never changed. Needs about 3 GB of free memory and 1 GB of disk."""
import gzip, math, os, pathlib, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent; RAW, WORK = ROOT / "Results/raw", ROOT / "work"; D = WORK / "records"
MAIN, HOLD, CENSUS = RAW / "full_main_records.jsonl.gz", RAW / "full_holdout_records.jsonl.gz", "Results/census_sites.csv"
M, H, S = (MAIN, "Results/sample.csv", "main"), (HOLD, "Results/holdout_sample.csv", "holdout"), (HOLD, "Results/holdout_strict.csv", "holdout")
STEPS = [  # script, arguments
    ("05_analyse.py", D / "main", "Results/sample.csv", "Results"), ("08_verify.py", D / "main", "Results/sample.csv", "Results"),
    ("09_posthoc.py", D / "main", "Results/sample.csv", "Results"), ("20_robustness.py", "Results", D / "main"),
    ("21_reload_analyse.py", "Results", D / "main", D / "reload"), ("23_rule_profile.py", D / "main", "Results"), ("25_why_engines_differ.py", D / "main", "Results"),
    ("13_pixel_analyse.py", D / "pixel", "Results/pixel_sample.csv", "Results"), ("17_pixel_verify.py", "Results", "sample", D / "pixel"),
    ("15_census_analyse.py", D / "census", "Results/sample.csv", "Results", "Results/pixel_elements.csv"), ("17_pixel_verify.py", "Results", "census", D / "census", "Results/sample.csv"),
    ("16_census_sites.py", "Results/sample.csv", "Results/contrast_by_site.csv", CENSUS), ("18_census_posthoc.py", "Results", D / "census"),
    ("26_worked_examples.py", "Results"), ("36_pilot_families.py", "Results"), ("44_human_power.py", "Results"),
    ("30_full_analyse.py", *M, "Results", CENSUS), ("30_full_analyse.py", *H, "Results"), ("30_full_analyse.py", *S, "Results/strict"),
    ("47_full_verify.py", *M, "Results", CENSUS), ("47_full_verify.py", *H, "Results"), ("47_full_verify.py", *S, "Results/strict"),
    ("48_shared_rates.py", HOLD, "Results/holdout_sample.csv", "Results"), ("50_qualweb_unsupported.py", "analyse", "Results", "Results/qualweb_sample.csv", RAW / "qualweb_trace.jsonl"),
    ("54_review_visible_text.py", "Results"), ("55_by_prompt_category.py", "Results"), ("56_category_recount.py",),
    ("59_scope_checks.py", *M, "Results", CENSUS), ("59_scope_checks.py", *H, "Results"), ("60_scope_recount.py", *M, "Results", CENSUS), ("60_scope_recount.py", *H, "Results"),
    ("61_both_decide.py", "Results")]
WITHHELD = {"human_repeats_by_distance.csv"}  # script 59 writes it from the single answers of the raters, which are not in this repository
RECOUNT = {l for f in ("full_verify", "scope_recount_main", "scope_recount_holdout") for l in (ROOT / f"Results/{f}.txt").read_text(encoding="utf8").splitlines()}  # 47 and 60 end with an error for known values; every line must be a stored one
NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")

def same(a, b):
    a, b = ((gzip.decompress(x.read_bytes()) if x.suffix == ".gz" else x.read_bytes()).replace(b"\r\n", b"\n") for x in (a, b))
    if a == b: return "equal"
    a, b = a.decode("utf-8-sig"), b.decode("utf-8-sig"); x, y = NUMBER.findall(a), NUMBER.findall(b)
    ok = NUMBER.sub("#", a) == NUMBER.sub("#", b) and len(x) == len(y) and all(p == q or math.isclose(float(p), float(q), rel_tol=1e-9, abs_tol=1e-12) for p, q in zip(x, y))
    return "equal up to 1e-9" if ok else "DIFFERENT"

def unpack():
    (D / "main").mkdir(parents=True, exist_ok=True)
    for src, dst in [(f, D / "main" / f.name[:-3]) for f in RAW.glob("audit_*.gz")] + [(RAW / "build_log.jsonl.gz", D / "main/build_log.jsonl")] + [(RAW / f"{a}_records.jsonl.gz", D / f"{b}_0.jsonl") for a, b in (("reload", "reload"), ("pixel_sample", "pixel"), ("pixel_census", "census"))]:
        with gzip.open(src) as i, open(dst, "wb") as o: shutil.copyfileobj(i, o)

def run(job):
    n, (script, *args) = job; w = WORK / f"step{n:02}"; shutil.rmtree(w, ignore_errors=True); raw = script[:2] in ("55", "56", "61")  # these look for the records inside Results/
    shutil.copytree(ROOT / "Code", w / "Code"); shutil.copytree(ROOT / "Results", w / "Results", ignore=None if raw else shutil.ignore_patterns("raw"))
    for f in w.rglob("*"):
        if f.is_file(): os.utime(f, (1e9, 1e9))
    t = time.time(); p = subprocess.run([sys.executable, "-X", "utf8", f"Code/{script}", *map(str, args)], cwd=w, capture_output=True, text=True, encoding="utf8", errors="replace")
    wrote = [f.relative_to(w) for f in sorted((w / "Results").rglob("*")) if f.is_file() and f.stat().st_mtime > 1e9 + 1 and f.name not in WITHHELD]
    R = {f: same(w / f, ROOT / f) if (ROOT / f).exists() else "NOT STORED" for f in wrote}; wrong = [f"{f.as_posix()}: {r}" for f, r in R.items() if not r.startswith("equal")]
    good = (p.returncode == 0 or script[:2] in ("47", "60") and set(p.stdout.splitlines()) <= RECOUNT) and not wrong
    print(f"{'ok  ' if good else 'FAIL'} {script} {args[1] if script[:2] == '17' else ''}{' '.join(str(a) for a in args if str(a) in ('main', 'holdout', 'Results/strict'))}: {len(R)} files compared, {time.time() - t:.0f} s", flush=True)
    if not good: print("     " + "\n     ".join(wrong + p.stderr.strip().splitlines()[-4:] + p.stdout.strip().splitlines()[-3:]), flush=True)
    else: shutil.rmtree(w, ignore_errors=True)
    return good

if __name__ == "__main__":
    jobs = [(n, s) for n, s in enumerate(STEPS) if not sys.argv[1:] or s[0][:2] in sys.argv[1:]]; unpack()
    with ThreadPoolExecutor(2) as e: R = list(e.map(run, jobs))
    print(f"{sum(R)} of {len(R)} steps repeat the stored results"); sys.exit(not all(R))
