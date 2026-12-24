from t5 import *
def key(w):
    w.run("a","mint","wip","tok001 login"); w.git("b","switch","-qc","f"); w.run("b","draft","start"); w.run("b","mint","wip","tok001, login"); w.commit("b"); w.log.clear(); w.validate("b"); w.run("b","check"); w.run("b","system","fetch"); w.run("b","check"); w.validate("b")
def other(w):
    "ordinary: b behind by one retirement/one grant"
    w.mint("a"); w.land("a"); w.pull("b"); w.run("b","system","fetch"); w.git("b","switch","-qc","f"); w.run("b","draft","start"); w.mint("b"); w.commit("b"); w.run("a","retire","DEC-1","--force","--now"); w.log.clear(); w.file("b","docs/n.md","tok900","\nSee DEC-1.\n"); w.commit("b"); w.validate("b"); w.run("b","check")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="ab",keys=("dec","not","wip"))
