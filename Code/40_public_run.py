"""Visit the public home pages with progress bars. Safe to stop with Ctrl+C and to start again: pages with a record are not visited again.
Usage: python 40_public_run.py <scratch folder> <results dir> trial|run [--workers 4]
trial: draws the list and measures five pages with ranks above 100,000. They are in no part of the sample.
run:   checks the hashes, then visits the pages in the random order until both parts are full (public_rules.py)."""
import argparse, ctypes, gzip, hashlib, io, json, pathlib, re, subprocess, sys, threading, time, urllib.request, zipfile
from datetime import datetime

import numpy as np, pandas as pd
from tqdm import tqdm

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import public_rules as rules

HERE = pathlib.Path(__file__).resolve().parent
TRANCO = "https://tranco-list.eu"
FROZEN = ["public_rules.py", "rules.py", "03_audit.cjs", "11_pixel_contrast.cjs", "14_pixel_census.cjs", "27_full_measure.cjs", "39_public_measure.cjs", "40_public_run.py", "41_public_analyse.py", "42_public_recount.py"]


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


# ---- the list and the random order
def read_list(path):
    with zipfile.ZipFile(path) as z:
        t = pd.read_csv(io.BytesIO(z.read("top-1m.csv")), names=["rank", "domain"], keep_default_na=False)
    if not (t["rank"].tolist() == list(range(1, len(t) + 1)) and len(t) > rules.RANKS and t.domain.str.fullmatch(r"[a-z0-9_.-]+\.[a-z0-9-]+").all()):
        sys.exit("the Tranco list does not have the expected form")
    return t


def draw(t):
    """The order depends on the list and on the seed only. Places 1 to CAP are the sample; the trial pages come from ranks that cannot be in it."""
    g = np.random.default_rng(rules.SEED)
    sample, rest = t[t["rank"] <= rules.RANKS], t[t["rank"] > rules.RANKS]
    sample = sample.iloc[g.permutation(len(sample))[: rules.CAP]].assign(place=lambda x: range(1, len(x) + 1))
    trial = rest.iloc[g.permutation(len(rest))[:5]].assign(place=range(1, 6))
    return sample[["place", "rank", "domain"]], trial[["place", "rank", "domain"]]


def fetch_list(raw):
    ready = sorted(raw.glob("tranco_*.zip"))
    if ready:
        return ready[0]
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (research script)"}), timeout=60).read()
    name = get(f"{TRANCO}/top-1m-id").decode().strip()
    if not re.fullmatch(r"[A-Z0-9]{4,8}", name):
        sys.exit(f"unexpected list ID: {name[:40]!r}")
    data = get(f"{TRANCO}/download_daily/{name}")
    f = raw / f"tranco_{name}.zip"
    f.with_suffix(".part").write_bytes(data)
    read_list(f.with_suffix(".part"))
    f.with_suffix(".part").rename(f)
    print(f"Tranco list {name}, permanent address {TRANCO}/list/{name}")
    return f


# ---- the computer
class Memory(ctypes.Structure):
    _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in ("total", "free", "pt", "pf", "vt", "vf", "x")]


def free_gb():
    m = Memory()
    m.n = ctypes.sizeof(Memory)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.free / 2**30


def awake(on):   # no idle sleep while this runs
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)


def other_run_active():
    c = "@(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ? { $_.CommandLine -match '28_run_full' }).Count"
    return subprocess.run(["powershell", "-NoProfile", "-Command", c], capture_output=True, text=True).stdout.strip() not in ("", "0")


# ---- the records
def keep(best, lines):
    """Add records to place -> record. A line that a stop cut off is dropped, and that page is visited again. A full record replaces a light one."""
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r["place"] not in best or best[r["place"]].get("light"):
            best[r["place"]] = r
    return best


class Run:
    def __init__(self, a, order, listed, out, proxy="", everything=False):
        self.a, self.out, self.listed, self.proxy, self.everything = a, out, listed, proxy, everything
        self.domain = dict(zip(order.place, order.domain))
        self.records = {}
        for f in sorted(out.glob("w*.jsonl")):
            keep(self.records, open(f, encoding="utf8"))
            if f.stat().st_size and not f.read_bytes().endswith(b"\n"):     # a new record must not continue a cut line
                with open(f, "a", encoding="utf8") as h:
                    h.write("\n")
        self.busy, self.lock, self.stop, self.procs, self.dead = set(), threading.Lock(), threading.Event(), set(), {}

    def next_job(self):
        """The first place that can still matter, or None. 'wait' if only pages under way can decide."""
        with self.lock:
            if self.everything:
                todo = [p for p in self.domain if p not in self.records and p not in self.busy]
                job = (todo[0], True) if todo else None
            else:
                c = rules.choose(self.records, self.domain, self.listed)
                if c.waiting is None:
                    return None
                seen = rules.choose(self.records, self.domain, self.listed, skip_gaps=True)
                again = self.records.get(c.waiting)
                if again is not None and c.waiting not in self.busy:          # seen without engines, but it belongs to part R after all
                    job = (c.waiting, True)
                else:
                    last = max(seen.modern) if seen.full else rules.CAP       # both parts could be filled up to here; only earlier gaps can still change them
                    gap = next((p for p in self.domain if p <= last and p not in self.records and p not in self.busy), None)
                    if gap is None:
                        return "wait" if self.busy else None
                    before = sum(p < gap for p in seen.random)
                    job = (gap, before < rules.PART)
            if job:
                self.busy.add(job[0])
            return job

    def worker(self, i, lane, bars):
        proc, log, mine = None, open(self.out / f"w{i}.log", "a", encoding="utf8"), self.out / f"w{i}.jsonl"
        mine.touch()
        records = open(mine, encoding="utf8")
        records.seek(0, 2)
        limits = json.dumps(dict(share=rules.SHARE, minText=rules.MIN_TEXT, load=rules.LOAD_SECONDS, browser=rules.BROWSER, proxy=self.proxy))

        def start():
            p = subprocess.Popen(["node", str(HERE / "39_public_measure.cjs"), str(self.a.scratch / "node/node_modules"), str(self.a.scratch / "eng2/node_modules"), str(mine), limits],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True, encoding="utf8", bufsize=1)
            self.procs.add(p)
            return p

        while not self.stop.is_set():
            while free_gb() < 1.5 and not self.stop.is_set():
                lane.set_description_str(f"   worker {i + 1}: waiting, less than 1.5 GB of memory is free")
                time.sleep(3)
            job = self.next_job()
            if job is None:
                break
            if job == "wait":
                lane.set_description_str(f"   worker {i + 1}: waiting for pages under way")
                time.sleep(1)
                continue
            place, full = job
            lane.reset(total=1)
            lane.set_description_str(f"   worker {i + 1}: place {place:>5} loading")
            if proc is None or proc.poll() is not None:
                proc = start()
            ended = False
            try:
                proc.stdin.write(json.dumps(dict(place=int(place), domain=self.domain[place], full=full)) + "\n")
                proc.stdin.flush()
                for line in proc.stdout:
                    if not line.startswith("@@"):
                        continue
                    m = json.loads(line[2:])
                    if m["t"] == "el":
                        lane.total, lane.n = max(1, m["n"]), m["done"]
                        lane.set_description_str(f"   worker {i + 1}: place {place:>5} text   ")
                        lane.refresh()
                    elif m["t"] == "done":
                        ended = True
                        break
            except OSError:
                pass
            if self.stop.is_set():
                break
            if not ended:                                                     # the worker died: a new process, one more attempt, then a record of the failure
                proc, self.dead[place] = None, self.dead.get(place, 0) + 1
                if self.dead[place] == 2:
                    with open(mine, "a", encoding="utf8") as f:
                        f.write(json.dumps(dict(place=int(place), reason="loaded, but not measured", err="browser process ended twice", items=[])) + "\n")
            with self.lock:
                keep(self.records, records.readlines())
                self.busy.discard(place)
                self.show(bars)
        if proc and proc.poll() is None:
            proc.stdin.close()
            proc.wait(30)
        lane.set_description_str(f"   worker {i + 1}: finished")

    def show(self, bars):
        c = rules.choose(self.records, self.domain, self.listed, skip_gaps=True)
        for bar, n in zip(bars, (len(self.records), len(c.random), len(c.modern))):
            bar.n = n
            bar.refresh()

    def go(self):
        look = dict(dynamic_ncols=True)
        bars = [tqdm(total=len(self.domain), desc="places looked at (at most)", unit="page", position=0, smoothing=.02, **look),
                tqdm(total=rules.PART, desc="part R, random pages      ", unit="page", position=1, bar_format="{desc} |{bar:30}| {n_fmt}/{total_fmt}", **look),
                tqdm(total=rules.PART, desc="part M, modern colours    ", unit="page", position=2, bar_format="{desc} |{bar:30}| {n_fmt}/{total_fmt}", **look)]
        lanes = [tqdm(total=1, desc=f"   worker {i + 1}: starting", position=3 + i, leave=False, bar_format="{desc} |{bar:24}| {n_fmt}/{total_fmt}", **look) for i in range(self.a.workers)]
        self.show(bars)
        threads = [threading.Thread(target=self.worker, args=(i, lanes[i], bars), daemon=True) for i in range(self.a.workers)]
        awake(True)
        try:
            for t in threads:
                t.start()
            while any(t.is_alive() for t in threads):
                for t in threads:
                    t.join(.5)
            return all(p in self.records for p in self.domain) if self.everything else rules.choose(self.records, self.domain, self.listed).waiting is None
        except KeyboardInterrupt:
            print("\nStopped. Start the same command again to go on from here.")
            return False
        finally:
            self.stop.set()
            for p in list(self.procs):
                if p.poll() is None:
                    subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
            for b in (*lanes, *bars):
                b.close()
            awake(False)


def pack(run, target):
    """One gzip file with the final record of every place, outside the scratch folder."""
    part = target.with_suffix(".part")
    with gzip.open(part, "wt", encoding="utf8") as f:
        for place in sorted(run.records):
            f.write(json.dumps(run.records[place], separators=(",", ":")) + "\n")
    part.replace(target)


def check_hashes(results):
    f = results / "public_freeze_hashes.txt"
    if not f.exists():
        sys.exit("Results/public_freeze_hashes.txt is missing. The scripts and the plan are hashed after the trial and before the run.")
    got = dict(reversed(line.split(" *", 1)) for line in f.read_text(encoding="utf8").splitlines() if " *" in line)
    missing = [x for x in [*(f"Code/{x}" for x in FROZEN), "Results/raw/public_order.csv.gz"] if x not in got]
    changed = [x for x, h in got.items() if not (results.parent / x).exists() or sha(results.parent / x) != h]
    if missing or changed:
        sys.exit(f"not hashed: {missing}, changed after the hashes were written: {changed}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("scratch", type=pathlib.Path)
    p.add_argument("results", type=pathlib.Path)
    p.add_argument("mode", choices=["trial", "run"])
    p.add_argument("--workers", type=int, default=4)
    a = p.parse_args()
    a.scratch, a.results = a.scratch.resolve(), a.results.resolve()
    if other_run_active():
        sys.exit("run_full.cmd is still running. Start this one after it has finished.")
    raw, trial = a.results / "raw", a.mode == "trial"
    if not trial:
        check_hashes(a.results)
    what = "download the Tranco list (once) and visit 5 public home pages" if trial else f"visit public home pages, one visit each and at most {rules.CAP:,} pages"
    if input(f"This will {what}.\nType YES to agree: ").strip() != "YES":
        sys.exit("Nothing was visited.")
    t = read_list(fetch_list(raw))
    sample, five = draw(t)
    f = raw / "public_order.csv.gz"
    if not f.exists():
        sample.to_csv(f, index=False, compression=dict(method="gzip", mtime=0))
    if not pd.read_csv(f, keep_default_na=False).equals(sample.reset_index(drop=True)):
        sys.exit("Results/raw/public_order.csv.gz is not the order that the list and the seed give")
    out = a.scratch / ("public_trial" if trial else "public")
    out.mkdir(parents=True, exist_ok=True)
    began, run = time.time(), Run(a, five if trial else sample, set(t.domain[: rules.RANKS]), out, everything=trial)
    done = run.go()
    pack(run, raw / ("public_trial_records.jsonl.gz" if trial else "public_records.jsonl.gz"))
    if trial:
        for place, r in sorted(run.records.items()):
            print(f"trial page {place}: {r.get('reason') or 'measured'}, {len(r['items'])} text elements, {r.get('ms', 0) / 1000:.0f} s")
    c = rules.choose(run.records, run.domain, run.listed)
    if not trial:
        print(f"places {len(run.records)}, part R {len(c.random)}, part M {len(c.modern)}")
    print(f"{'FINISHED' if done else 'NOT FINISHED'} {datetime.now():%Y-%m-%d %H:%M} after {(time.time() - began) / 3600:.1f} h")


if __name__ == "__main__":
    main()
