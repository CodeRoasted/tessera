"""The harness can fail. Planted fault: the read-back is ignored and every push counts as won (fuzz.PLANT). Clone a's push is
held until b has minted; the oracle must name one number printed for two documents. argv[3] = plain: the same steps, no fault."""
import sys; from lib import *; from oracle import *; import fuzz
w = World(Path(sys.argv[2]), Path(sys.argv[1]), plant="" if sys.argv[3:] == ["plain"] else fuzz.PLANT)
try:
    g = []; got = lambda c, r: g.extend((i, TOK.findall((w.root / c / p).read_text())[0]) for i, p in fuzz.GRANT.findall(r.out))
    w.t("a", "status"); w.t("b", "status"); w.fault("a", "hold", "push"); p = w.popen("a", "mint", "dec", "tok001")
    while not (w.root / "fault/fired").exists(): time.sleep(.05)
    q = w.popen("b", "mint", "dec", "tok002"); got("b", w.end("b", ("mint", "dec", "tok002"), q)); (w.root / "fault/go").touch(); got("a", w.end("a", ("mint", "dec", "tok001"), p)); w.unfault("a")
    bad = judge(w, g); print("\n".join(w.log)); print("oracle:", bad); print("VERDICT: " + ("broken" if bad else "held"))
finally: w.close()
