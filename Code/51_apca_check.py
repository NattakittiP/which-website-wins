"""Compares apca() of 30_full_analyse.py with the published library on 20,000 random colour pairs, seed 20270616.
python 51_apca_check.py <apca-w3.js from github.com/Myndex/apca-w3> <out.txt>"""
import hashlib, json, pathlib, random, re, subprocess, sys
here, js = pathlib.Path(__file__).parent, pathlib.Path(sys.argv[1])
src = (here / "30_full_analyse.py").read_text(encoding="utf8"); ns = {}; exec(src[src.index("def apca"):src.index("ARMS =")], ns)
g = random.Random(20270616); P = [((0x88,) * 3, (255,) * 3), ((255,) * 3, (0x88,) * 3), ((0,) * 3, (0xaa,) * 3), ((0xaa,) * 3, (0,) * 3)] + [tuple(tuple(g.randrange(256) for _ in range(3)) for _ in range(2)) for _ in range(20000)]
lib = re.sub(r"(?m)^\s*(import .*$|export (default )?)", "", js.read_text(encoding="utf8"))
run = "const {APCAcontrast,sRGBtoY}=new Function(LIB+';return {APCAcontrast,sRGBtoY}')();console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0,'utf8')).map(([t,b])=>APCAcontrast(sRGBtoY(t),sRGBtoY(b)))))".replace("LIB", json.dumps(lib))
(tmp := pathlib.Path(sys.argv[2]).with_suffix(".cjs")).write_text(run, encoding="utf8")
O = json.loads(subprocess.run(["node", str(tmp)], input=json.dumps(P), capture_output=True, text=True, check=True).stdout); tmp.unlink()
d = max(abs(a - ns["apca"](*p)) for a, p in zip(O, P)); assert len(O) == len(P) == 20004 and d < 1e-9
pathlib.Path(sys.argv[2]).write_text(f"apca-w3.js sha256 {hashlib.sha256(js.read_bytes()).hexdigest()}\npairs {len(P)}, largest absolute difference in Lc {d:.3g}\n" + "".join(f"text {p[0]} on {p[1]}: library {a:.4f}, ours {ns['apca'](*p):.4f}\n" for p, a in zip(P[:4], O)), encoding="utf8")
