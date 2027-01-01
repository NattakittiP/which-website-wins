"""Second count of the choice of pages and of the three tests, written without pandas, scipy, public_rules.py or rules.py.
Usage: python 42_public_recount.py <records.jsonl.gz> <order.csv.gz> <tranco zip> <public_tests.csv>. Ends with an error if a number differs."""
import csv, gzip, io, json, math, sys, zipfile

PART, MIN_PART, CAP, SHARE = 50, 30, 8000, 0.10


def recount(records, places, listed):
    r_part, m_part, seen = [], [], []
    for p in places:
        if len(r_part) == PART and len(m_part) == PART:
            break
        x = records[p]
        if "reason" in x and x["reason"]:
            continue
        host = x["host"].lower()
        ends = [host[k:] for k in [0] + [i + 1 for i, ch in enumerate(host) if ch == "."] if "." in host[k:] and host[k:] in listed]
        site = ends[0] if ends else host.removeprefix("www.")
        mark = (site, site[: site.index(".")] if "." in site else site, x["text"])
        if any(a == b for old in seen for a, b in zip(old, mark)):
            continue
        seen.append(mark)
        if len(r_part) < PART:
            r_part.append(p)
        elif x["outside"] >= SHARE:
            m_part.append(p)
    return r_part, m_part


def ibm(rows):
    return {u for rule, outcome, u, _ in rows if rule == "text_contrast_sufficient" and outcome == "F" and u >= 0}


def hcs(rows):
    return {u for rule, outcome, u, _ in rows if ("1_4_3.G18.Fail" in rule or "1_4_3.G145.Fail" in rule) and outcome == "F" and u >= 0}


def sign_test(records, pages, engine, find, only_below):
    up = down = 0
    for p in pages:
        x = records[p]
        if any("rows" not in x[arm][engine] for arm in ("scroll", "rgb", "again")):
            continue
        a, b, c = (find(x[arm][engine]["rows"]) for arm in ("scroll", "rgb", "again"))
        if only_below:
            low = {i["uid"] for i in x["items"] if not i.get("disabled") and i.get("ratio") is not None and i["ratio"] < i["thr"]}
            if not low:
                continue
            a, b, c = a & low, b & low, c & low
        up += len(b) > len(a) and len(b) > len(c)
        down += len(b) < len(a) and len(b) < len(c)
    n, k = up + down, max(up, down)
    return up, down, min(1.0, 2 * sum(math.comb(n, j) for j in range(k, n + 1)) / 2**n) if n else 1.0


def main():
    records = {x["place"]: x for x in map(json.loads, gzip.open(sys.argv[1], "rt", encoding="utf8"))}
    places = [int(x["place"]) for x in csv.DictReader(gzip.open(sys.argv[2], "rt", encoding="utf8"))]
    with zipfile.ZipFile(sys.argv[3]) as z:
        listed = {x[1] for x in csv.reader(io.TextIOWrapper(z.open("top-1m.csv"), "utf8")) if int(x[0]) <= 100_000}
    r_part, m_part = recount(records, places, listed)
    mine = [sign_test(records, m_part, "ibm", ibm, False), sign_test(records, m_part, "hcs", hcs, False), sign_test(records, m_part, "ibm", ibm, True)]
    order, holm, top = sorted(range(3), key=lambda i: mine[i][2]), [0.0] * 3, 0.0
    for rank, i in enumerate(order):
        top = max(top, min(1.0, (3 - rank) * mine[i][2]))
        holm[i] = top
    tested = len(m_part) >= MIN_PART
    for (up, down, p), h, t in zip(mine, holm, list(csv.DictReader(open(sys.argv[4], encoding="utf8")))):
        same = up == int(t["more"]) and down == int(t["fewer"]) and (t["supported"] == "True") == (tested and h < .05 and up > down)
        if tested:
            same = same and math.isclose(p, float(t["p"]), rel_tol=1e-9) and math.isclose(h, float(t["p_holm"]), rel_tol=1e-9)
        print(t["prediction"], up, down, "same" if same else "DIFFERENT")
        if not same:
            sys.exit(1)
    print(f"recount agrees: part R {len(r_part)}, part M {len(m_part)}")


if __name__ == "__main__":
    main()
