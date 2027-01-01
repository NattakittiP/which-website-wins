"""How well the group measurement agrees with the earlier single one, on pilot websites of the main sample. Usage: python 33_group_agreement.py <folder with w*.jsonl> Results/raw/pixel_census_records.jsonl.gz"""
import sys, json, gzip, glob, collections as C, statistics as st
new = {(r := json.loads(l))["site"]: r for f in glob.glob(sys.argv[1] + "/w*.jsonl") for l in open(f, encoding="utf8")}; old = {(r := json.loads(l))["site"]: r for l in gzip.open(sys.argv[2], "rt", encoding="utf8")}
v = lambda i: "not measured" if i.get("ratio") is None else "above" if i["ratio"] >= i["thr"] else "below"; T, d, items = C.defaultdict(C.Counter), [], [i for r in new.values() for i in r["items"]]
for s, r in new.items():
    o = {i["uid"]: i for i in old[s]["items"]}
    for i in r["items"]:
        if i["uid"] in o and o[i["uid"]]["tag"] == i["tag"]: a = o[i["uid"]]; T[i["how"]][v(a), v(i)] += 1; d += [abs(a["ratio"] - i["ratio"]) / a["ratio"]] if a.get("ratio") and i.get("ratio") else []
print(len(new), "websites,", sum(bool(r.get("err")) for r in new.values()), "failed,", len(items), "text elements,", sum(i["how"] == "group" for i in items), "measured in a group")
for h, c in T.items(): n = sum(c.values()); k = sum(x for (a, b), x in c.items() if a == b); print(f"{h}: {k} of {n} have the class of the earlier single measurement ({k / n:.4f});", ", ".join(f"{a} -> {b} {x}" for (a, b), x in c.most_common() if a != b))
print(f"ratio against the earlier one: {len(d)} pairs, {sum(x < .01 for x in d) / len(d):.4f} within 1%, median relative difference {st.median(d):.4f}")
g = [i for i in items if "again" in i]; print("repeated singly in the same load:", len(g), "same class", sum(isinstance(i["again"], (int, float)) and (i["again"] < i["thr"]) == (i["ratio"] < i["thr"]) for i in g))
c = [i for i in items if i.get("css") and i.get("ratio")]; print("style sheet calculation:", len(c), "compared, same class", sum((i["css"] < i["thr"]) == (i["ratio"] < i["thr"]) for i in c))
