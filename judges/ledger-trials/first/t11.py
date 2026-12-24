from t7 import *
def p8(w):
    "the validation judges the remote's ledgers, the check a stale view"
    w.mint("a"); w.land("a"); w.pull("b"); w.run("b","system","fetch"); w.drafting("b","f"); w.mint("b"); w.file("b","docs/n.md","tok900","\nSee DEC-1.\n"); w.commit("b")
    w.run("a","retire","DEC-1","--force","--now"); w.log.clear()
    for _ in range(2):
        r=w.run("b","draft","stop","--plan"); w.run("b","check")
        d=re.search(r"^digest (\w+)",r.out,re.M)
        if d: w.word("b","draft","stop","--digest",d[1]); break
def p11(w):
    "DEC-2's number landed by hand in the file the next mint would write, already bound by an adoption at another number?"
    w.mint("a","not"); w.land("a"); w.hand("b","not",2); w.land("b"); w.log.clear(); r=w.run("a","mint","not","tok903"); w.pull("a"); r=w.run("a","adopt","docs/not","--plan"); w.run("a","adopt","docs/not"); w.run("a","mint","not","tok904")
def p11b(w):
    "a file bound as NOT-1 stands at docs/not/NOT-2.md on main"
    w.mint("a","not"); w.land("a"); w.git("a","mv","docs/not/NOT-1.md","docs/not/NOT-2.md"); w.land("a","move"); w.run("a","sync"); w.log.clear(); r=w.run("b","mint","not","tok903"); w.pull("b"); w.run("b","adopt","docs/not","--plan"); w.run("b","mint","not","tok903"); w.run("b","mint","not","tok905","--provisional")
def wi(w):
    "p9's way out by hand: a real merge"
    w.mint("a"); w.land("a"); w.hand("b","dec",7); w.land("b"); w.git("a","switch","-qc","f"); w.file("a","docs/x.md","tok900"); w.commit("a"); w.log.clear(); w.mint("a"); w.git("a","merge","-q","--no-edit","origin/main"); w.sh("a","tessr adopt docs/dec --plan"); w.run("a","adopt","docs/dec"); w.mint("a")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="ab")
