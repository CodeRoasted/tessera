import time
from t20 import *
def setup3(w):
    w.mint("a"); w.mint("a"); two_=w.head("dec"); w.mint("c"); w.rewind("dec",two_); w.run("b","system","fetch"); w.run("b","status"); return two_
def ra(w):
    "three mints of one engine wait while the first is in flight: one group"
    two_=setup3(w); w.log.clear(); g=Gate(w,"b",("mint","dec","tok901")); extra=[]; p=0
    while (x:=g.at()):
        if x[:2]==("before","push"):
            p+=1
            if p==1:
                undo(w,two_)
                for t in ("tok902","tok903"): i=w.begin("b",("mint","dec",t)); extra.append((i,w.popen("b",("mint","dec",t))))
                time.sleep(1.5)
        g.go(x)
    r=g.p.wait(); 
    end=time.time()+40
    while any(q.poll() is None for _,q in extra) and time.time()<end:
        x=None
        for f in (w.root/"fault").glob("at.b.*"):
            if f.suffix in (".before",".after"): x=(f.suffix[1:],f.read_text().strip(),f)
        if x: g.go(x)
        time.sleep(.01)
    g.end(); [w.end(i,q) for i,q in extra]; rows(w,"end"); w.mint("a")
def rf(w):
    "floor 3 and DEC-3 (by hand, landed), or DEC-7, arrive together"
    two_=setup3(w); w.log.clear(); 
    def m(): undo(w,two_); w.hand("a","dec",7); w.land("a")
    weave.held(w,"b",("mint","dec","tok901","--also","tok902"),"push",m); rows(w,"end"); w.pull("a"); w.run("a","adopt","docs/dec","--plan"); w.run("a","adopt","docs/dec"); w.mint("b"); w.run("a","check")
def rf3(w):
    two_=setup3(w); w.log.clear()
    def m(): undo(w,two_); w.hand("a","dec",3); w.land("a")
    weave.held(w,"b",("mint","dec","tok901"),"push",m); rows(w,"end"); w.mint("b"); w.run("a","check")
def rk(w):
    "place: the released key is minted again by another clone, at once"
    for _ in range(2): w.mint("a","wip")
    two_=w.head("wip"); w.mint("c","wip"); w.rewind("wip",two_); w.run("b","system","fetch"); w.run("b","status"); w.log.clear()
    def und(): w.clear("c"); [w.git("c","push","-q","origin",f"{s}:refs/tessera/alloc/{k}",check=False) for k,s in hd.items()]; w.redeclare("c")
    hd={k:w.head(k) for k in w.keys}; hd["wip"]=two_; g=Gate(w,"b",("mint","wip","tok901 login")); p=0
    while (x:=g.at()):
        if x[:2]==("before","push"):
            p+=1
            if p==1: und()
            if p==2: w.run("a","mint","wip","tok901, login")
        g.go(x)
    g.end(); w.run("a","mint","wip","tok901, login"); w.log.append(w.git("r.git","show","refs/tessera/alloc/wip:entries"))
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="abc",keys=("dec","not","wip"))
