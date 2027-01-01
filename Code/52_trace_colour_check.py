"""Second reading of the colours in the QualWeb trace: calculates every written colour without the browser and compares.
python 52_trace_colour_check.py <trace.jsonl> <list of pages to trace again.json>"""
import json,re,sys,math
def parse(w):
    n=[float(x) for x in re.findall(r"-?\d*\.?\d+(?:e-?\d+)?",w.split("(",1)[1])]; a=n[3] if len(n)>3 else 1.
    if w.startswith("rgb"): return n[:3]+[a]
    if w.startswith("color(srgb"): return [min(1,max(0,x))*255 for x in n[:3]]+[a]
    if w.startswith("oklch"): L,C,h=n[:3]; A,B=C*math.cos(math.radians(h)),C*math.sin(math.radians(h))
    elif w.startswith("oklab"): L,A,B=n[:3]
    else: return None
    l,m,s=[x**3 for x in (L+.3963377774*A+.2158037573*B,L-.1055613458*A-.0638541728*B,L-.0894841775*A-1.291485548*B)]
    lin=(4.0767416621*l-3.3077115913*m+.2309699292*s,-1.2684380046*l+2.6097574011*m-.3413193965*s,-.0041960863*l-.7034186147*m+1.707614701*s)
    g=lambda x:12.92*x if abs(x)<=.0031308 else math.copysign(1.055*abs(x)**(1/2.4)-.055,x)
    return [min(1,max(0,g(x)))*255 for x in lin]+[a]
bad=set(); n=skip=0
for l in open(sys.argv[1],encoding="utf8"):
    r=json.loads(l)
    for i in r.get("items",[]):
        for w,c in [(i["written"],i["fg"])]+[(x["written"],x["color"]) for x in i["layers"] if "color" in x]:
            p=parse(w); n+=1
            if p is None: skip+=1; print("other",w); continue
            c=[min(255,max(0,v)) for v in c[:3]]+[c[3]]
            if max(abs(a-b) for a,b in zip(p[:3],c[:3]))>2 or abs(p[3]-c[3])>.006: bad.add(r["site"]); print(r["site"][-6:],w,[round(v,2) for v in c],[round(v,2) for v in p])
print(n,"colours",skip,"skipped; pages with a wrong colour:",len(bad)); json.dump(sorted(bad),open(sys.argv[2],"w"))
