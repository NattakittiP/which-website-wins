"""Run the long measurements with progress bars. Safe to stop with Ctrl+C and to start again: finished websites are skipped.
Usage: python 28_run_full.py <scratch folder> <results dir> [--workers 4] [--sets main,holdout] [--limit N]
Steps: build the held-out websites, measure every website of the main sample, measure the held-out ones, pack the records into <results dir>/raw."""
import sys, json, hashlib, time, gzip, shutil, queue, ctypes, argparse, pathlib, threading, subprocess
from tqdm import tqdm
P = argparse.ArgumentParser(); P.add_argument("scratch"); P.add_argument("results"); P.add_argument("--workers", type=int, default=4); P.add_argument("--sets", default="main,holdout"); P.add_argument("--limit", type=int, default=0); P.add_argument("--list"); P.add_argument("--out", default="full"); a = P.parse_args()
S, R, HERE = pathlib.Path(a.scratch).resolve(), pathlib.Path(a.results).resolve(), pathlib.Path(__file__).resolve().parent; stop = threading.Event(); procs = set(); T0 = time.time()
class MEM(ctypes.Structure): _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in ("total", "free", "pt", "pf", "vt", "vf", "x")]
def free_gb(): m = MEM(); m.n = ctypes.sizeof(MEM); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.free / 2**30
def awake(on): ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)   # no idle sleep while this runs
def rows(f):
    for l in open(f, encoding="utf8"):
        try: yield json.loads(l)
        except ValueError: pass                                                                      # a line cut off by a stop is measured again
def build(work):
    sites = sorted(p.name for p in (work / "sites").iterdir()); logs = lambda: sum(sum(1 for _ in open(f, encoding="utf8")) for f in work.glob("build_*.jsonl")); shards = 8
    if logs() >= len(sites): return tqdm.write(f"build: all {len(sites)} websites are already built")
    ps = [subprocess.Popen(["node", str(S / "build/02_build.mjs"), str(work), str(i), str(shards)], cwd=S / "build", stdout=subprocess.DEVNULL, stderr=open(work / f"b{i}.log", "a")) for i in range(shards)]; procs.update(ps)
    with tqdm(total=len(sites), initial=logs(), desc="Step 1/3 build held-out websites", unit="site", dynamic_ncols=True, smoothing=.05) as bar:
        while any(p.poll() is None for p in ps) and not stop.is_set(): time.sleep(2); bar.update(logs() - bar.n)
        bar.update(logs() - bar.n)
    procs.difference_update(ps)
    if logs() < len(sites): sys.exit(f"build stopped at {logs()} of {len(sites)} websites; start the same command again")
def measure(name, work, step):
    out = S / a.out / name; out.mkdir(parents=True, exist_ok=True); sites = sorted((p.stem for p in (work / "dist").glob("*.html")), key=lambda s: (hashlib.md5((s[:-2] + "order").encode()).hexdigest(), s)); sites = [s for s in pathlib.Path(a.list).read_text().split() if s in set(sites)] if a.list else sites; sites = sites[:a.limit] if a.limit else sites
    tries, good, items = {}, set(), 0
    for f in out.glob("w*.jsonl"):
        for r in rows(f): tries[r["site"]] = tries.get(r["site"], 0) + 1; (good.add(r["site"]), items := items + len(r["items"])) if not r.get("err") else None
    todo = [s for s in sites if s not in good and tries.get(s, 0) < 2]; done0 = len(sites) - len(todo); Q = queue.Queue(); [Q.put(s) for s in todo]; fail = []; lock = threading.Lock(); tot = dict(el=items)
    if not todo: return tqdm.write(f"{name}: all {len(sites)} websites are already measured")
    bars = dict(site=tqdm(total=len(sites), initial=done0, desc=f"{step} {name} websites", unit="site", position=0, dynamic_ncols=True, smoothing=.02), el=tqdm(desc="   text elements measured", initial=items, unit="el", position=1, dynamic_ncols=True, bar_format="{desc}: {n:,} ({rate_fmt})  {postfix}"))
    lane = [tqdm(total=1, desc=f"   worker {i + 1}: starting", position=2 + i, leave=False, dynamic_ncols=True, bar_format="{desc} |{bar:24}| {n_fmt}/{total_fmt}") for i in range(a.workers)]
    def worker(i):
        p = None; log = open(out / f"w{i}.log", "a", encoding="utf8")
        def start():
            q = subprocess.Popen(["node", str(HERE / "27_full_measure.cjs"), str(S / "node/node_modules"), str(S / "eng2/node_modules"), str(work), str(out / f"w{i}.jsonl")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True, encoding="utf8", bufsize=1); procs.add(q); return q
        while not stop.is_set():
            try: s = Q.get_nowait()
            except queue.Empty: break
            while free_gb() < 1.5 and not stop.is_set(): lane[i].set_description_str(f"   worker {i + 1}: waiting, less than 1.5 GB of memory is free"); time.sleep(5)
            if p is None or p.poll() is not None: p = start()
            seen, end = 0, None
            try:
                p.stdin.write(s + "\n"); p.stdin.flush()
                for l in p.stdout:
                    if not l.startswith("@@"): continue
                    m = json.loads(l[2:])
                    if m["t"] == "start": seen = 0; lane[i].reset(total=1); lane[i].set_description_str(f"   worker {i + 1}: {s[:13]}{s[-2:]} engines ")
                    elif m["t"] == "el": lane[i].total = max(1, m["n"]); lane[i].n = m["done"]; lane[i].set_description_str(f"   worker {i + 1}: {s[:13]}{s[-2:]} pixels  "); lane[i].refresh(); (lock.acquire(), bars["el"].update(max(0, m["done"] - seen)), lock.release()); seen = max(seen, m["done"])
                    elif m["t"] == "done": end = m; break
            except OSError: pass
            if stop.is_set(): break
            if end is None: p = None; tries[s] = tries.get(s, 0) + 1; (Q.put(s) if tries[s] < 2 else fail.append(s)); continue   # the worker died: new process, one more attempt
            with lock:
                if end.get("err"): fail.append(s); tqdm.write(f"   not measured: {s} ({end['err'][:80]})")
                bars["site"].update(1); bars["site"].set_postfix(failed=len(fail), free_memory=f"{free_gb():.1f} GB", refresh=False); bars["el"].set_postfix_str(f"running for {(time.time() - T0) / 3600:.1f} h")
        if p and p.poll() is None: p.stdin.close(); p.wait(30)
        lane[i].set_description_str(f"   worker {i + 1}: finished")
    th = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(a.workers)]; [t.start() for t in th]
    while any(t.is_alive() for t in th): [t.join(.5) for t in th]
    [b.close() for b in (*lane, bars["el"], bars["site"])]; tqdm.write(f"{name}: {len(sites) - len(fail)} of {len(sites)} websites measured" + (f", not measured: {', '.join(fail)}" if fail else ""))
def pack(name):
    f = sorted((S / a.out / name).glob("w*.jsonl")); size = sum(x.stat().st_size for x in f); z = R / "raw" / f"full_{name}_records.jsonl.gz"; best = {}
    for x in f:
        for k, r in enumerate(rows(x)): best[r["site"]] = (x, k) if r["site"] not in best or not r.get("err") else best[r["site"]]
    with gzip.open(z, "wt", encoding="utf8", compresslevel=6) as o, tqdm(total=size, unit="B", unit_scale=True, desc=f"Pack {name}", dynamic_ncols=True) as bar:
        for x in f:
            for k, r in enumerate(rows(x)): t = json.dumps(r, separators=(",", ":")); (o.write(t + "\n") if best[r["site"]] == (x, k) else None); bar.update(len(t))
    print("saved", z, f"{z.stat().st_size / 1e6:.0f} MB,", len(best), "websites")
if __name__ == "__main__":
    awake(True); sets = a.sets.split(","); done = False
    try:
        if "holdout" in sets and not a.list: build(S / "build/holdout")
        for k, n in enumerate(sets): measure(n, S / "build" / n, f"Step {k + 2}/3")
        done = True
    except KeyboardInterrupt: print("\nStopped. Start the same command again to go on from here.")
    finally:
        stop.set()
        for p in list(procs):
            if p.poll() is None: subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        if a.out == "full" and not a.list: [pack(n) for n in sets if (S / a.out / n).exists()]    # also after a stop, so that a copy outside the scratch folder always exists
        awake(False); print(f"FINISHED in {(time.time() - T0) / 3600:.1f} h") if done else None
