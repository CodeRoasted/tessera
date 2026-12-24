from t15 import *
def out(w):
    hist(w); w.run("a","system","fetch"); w.stop("a"); w.git("a","gc","-q","--prune=now"); w.delete("dec"); w.log.clear(); w.run("a","ledger","reset","dec","--floor","9","--plan"); w.button("a","dec","ledger","reset","dec","--floor","9"); w.run("a","ledger","reset","dec","--floor","9","--unknown","released","--plan"); w.button("a","dec","ledger","reset","dec","--floor","9","--unknown","released"); w.mint("a")
def killed(w, act="validation", third=True, twice=False):
    """b holds the draft, its validation is stopped once DEC-3, which c's purge recorded meanwhile, has landed and before anything releases it."""
    w.mint("a"); w.mint("a"); two=w.head("dec"); w.mint("c"); w.rewind("dec",two)
    pid=dr(w,"b","f","tok901 one"); w.push("b"); r=w.run("b","draft","stop","--plan"); d=re.search(r"^digest (\w+)",r.out,re.M)[1]; w.clone("d"); w.git("d","switch","-q","f"); w.run("d","status"); w.run("b","status"); w.log.clear()
    g=Gate(w,"b",("draft","stop","--digest",d)); first=True
    while (x:=g.at()):
        if x[:2]==("before","push") and first:
            first=False; w.purge("c"); w.git("c","push","-q","origin",f"{two}:refs/tessera/alloc/dec"); w.redeclare("c"); g.go(x); continue
        if x[:2]==(STAGE[0],STAGE[1]) and not first and STAGE[2]==0: g.go(x,"stop"); w.log.append(f"# engine of b killed {x[:2]}"); break
        if x[:2]==(STAGE[0],STAGE[1]) and not first: STAGE[2]-=1
        g.go(x)
    g.end(); rows=lambda t: w.log.append(f"{t} ROWS "+w.git("r.git","show","refs/tessera/alloc/dec:entries")+"\nMAP "+(w.git("r.git","show","refs/tessera/alloc/dec:map",check=False)))
    rows("killed")
    if third: w.validate("d"); rows("d")
    w.validate("b"); rows("b"); w.run("b","check"); w.mint("a"); w.run("b","resolve","DEC-3")
STAGE=["after","push",0]
def k1(w): STAGE[:]=["after","push",0]; killed(w)
def k2(w): STAGE[:]=["after","push",0]; killed(w,third=False)
def k3(w): STAGE[:]=["before","push",0]; killed(w)          # before the releasing push
def k4(w): STAGE[:]=["after","push",1]; killed(w)          # after the releasing push landed
def k5(w): STAGE[:]=["after","fetch",0]; killed(w)
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="abc")
