from t7 import *
from weave import Gate
def reb(w):
    "point 10: marks rebuilt after a rewind"
    w.mint("a"); one=w.head("dec"); w.mint("a"); w.rewind("dec",one); w.stop("a"); (w.root/"a/.git/tessera/high-water.json").write_text("{broken"); w.log.clear(); w.mint("a"); w.run("a","system","fetch","--rebuild-marks"); w.mint("a")
def two(w):
    "trace 2 whole: both mints held after their push, a reset joins both"
    w.mint("a"); w.run("b","system","fetch"); w.run("c","system","fetch"); one=w.head("dec")
    for c in "ab": w.run(c,"status")
    w.log.clear(); ga=Gate(w,"a",("mint","dec","tok901")); gb=None
    def upto(g,when="after"):
        while (x:=g.at()):
            if x[:2]==(when,"push"): return x
            g.go(x)
    xa=upto(ga); w.run("c","system","fetch"); w.rewind("dec",one); gb=Gate(w,"b",("mint","dec","tok902")); xb=upto(gb); w.log.append("# both landed, neither read back")
    w.button("c","dec","ledger","reset","dec"); ga.go(xa); ga.finish(); gb.go(xb); gb.finish(); w.log.append("ROWS "+w.git("r.git","show","refs/tessera/alloc/dec:entries"))
    w.land("a"); w.run("a","check"); w.run("b","check"); w.run("a","resolve","DEC-2")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="abc")
