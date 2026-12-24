from t30 import *
def n7(w, printed=False):
    "DEC-3 is the draft's of b; the remote is rewound to 2; c, which saw 3, purges: floor 3, deleted head at 2; b puts its own head at 3 back"
    w.mint("a"); w.mint("a"); two_=w.head("dec"); pid=dr(w,"b","f","tok901 one"); w.push("b"); w.validate("b",commit=False); w.git("b","stash","-qu"); three=w.head("dec"); w.run("c","system","fetch"); w.rewind("dec",two_); w.purge("c"); w.log.append("FLOOR "+w.git("r.git","show","refs/tessera/floor/DEC:purged")+" "+w.git("r.git","show","refs/tessera/floor/DEC:counter")); w.redeclare("c"); w.log.clear()
    if printed:
        r=w.run("b","system","fetch"); w.log.append("---"); w.git("b","switch","-q","main"); w.git("b","merge","-q","--no-edit","origin/main",check=False)
        x=w.run("b","ledger","reset","dec","--plan","--include",three,"--floor","3"); d=re.findall(r"^digest (\w+)",x.out,re.M)
        p=push_of(x)
        if p: w.sh("b",p)
        elif d: w.run("b","ledger","reset","dec","--include",three,"--floor","3","--confirm","dec","--digest",d[-1])
        w.git("b","switch","-q","f")
    else: w.git("b","push","-q","origin",f"{three}:refs/tessera/alloc/dec")
    rows(w,"back"); w.validate("b"); rows(w,"end"); w.run("b","check")
def n7p(w): n7(w,True)
def n7u(w):
    "no purge at a rewind: the reset of two histories, floors none; map obeyed"
def n8(w):
    "two registries, one push: dec taken in part, not kept; a third clone in between uses not's number"
    two_=None; w.mint("a"); w.mint("a"); two_=w.head("dec"); w.mint("c"); w.rewind("dec",two_); w.git("b","switch","-qc","f","origin/main"); w.run("b","draft","start"); [w.run("b","mint","dec",f"tok90{i}") for i in (1,2)]; [w.run("b","mint","not",f"tok91{i}") for i in (1,2)]; w.commit("b","d"); w.push("b"); r=w.run("b","draft","stop","--plan"); d=re.search(r"^digest (\w+)",r.out,re.M)[1]; w.clone("d"); w.git("d","switch","-q","f"); w.run("d","status"); w.run("b","status"); w.log.clear(); g=Gate(w,"b",("draft","stop","--digest",d)); p=0
    while (x:=g.at()):
        if x[:2]==("before","push"):
            p+=1
            if p==1: undo(w,two_)
            if p==2: w.validate("d"); w.land("d")
        g.go(x)
    g.end(); rows(w,"end"); w.log.append(w.git("r.git","show","refs/tessera/alloc/not:entries")); w.commit("b","v"); w.run("d","system","fetch"); w.run("d","check"); w.run("b","check")
def adopt_kept(w):
    "an adoption of two loose files: DEC-3 taken, DEC-4 stands"
    two_=setup3(w); w.file("b","docs/dec/l1.md","tok701"); w.file("b","docs/dec/l2.md","tok702"); w.git("b","add","-A"); w.log.clear(); weave.held(w,"b",("adopt","docs/dec"),"push",lambda:undo(w,two_)); rows(w,"end"); w.run("b","check"); w.mint("a")
def also_kept(w):
    two_=setup3(w); w.log.clear(); weave.held(w,"b",("mint","dec","tok901","--also","tok902","--also","tok903"),"push",lambda:undo(w,two_)); rows(w,"end"); w.log.append(" ".join(sorted(f.name+":"+f.read_text().split(chr(10))[0] for f in (w.root/"b/docs/dec").glob("*")))); w.run("b","check"); w.mint("a")
def json_kept(w):
    two_=setup3(w); w.log.clear(); weave.held(w,"b",("mint","dec","tok901","--also","tok902","--json"),"push",lambda:undo(w,two_))
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="abc",keys=("dec","not","wip"))
