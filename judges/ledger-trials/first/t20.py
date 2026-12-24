from t17 import *
def base(w, n=1):
    "a: 1,2; c: 3, rewound to 2; b holds a branch with n drafts, d (fresh) stands on it too"
    w.mint("a"); w.mint("a"); two_=w.head("dec"); w.mint("c"); w.rewind("dec",two_); w.git("b","switch","-qc","f","origin/main"); w.run("b","draft","start"); 
    for i in range(n): w.run("b","mint","dec",f"tok90{i+1}")
    w.commit("b","draft"); w.push("b"); r=w.run("b","draft","stop","--plan"); d=re.search(r"^digest (\w+)",r.out,re.M)[1]; w.clone("d"); w.git("d","switch","-q","f"); w.run("d","status"); w.run("b","status"); w.log.clear(); return two_,d
def undo(w,two_): w.purge("c"); w.git("c","push","-q","origin",f"{two_}:refs/tessera/alloc/dec"); w.redeclare("c")
def rows(w,t): w.log.append(f"{t} ROWS "+w.git("r.git","show","refs/tessera/alloc/dec:entries")+"\nMAP "+(w.git("r.git","show","refs/tessera/alloc/dec:map",check=False)))
def between(w, n, act, stop=None):
    two_,d=base(w,n); g=Gate(w,"b",("draft","stop","--digest",d)); pushes=0
    while (x:=g.at()):
        if x[:2]==("before","push"):
            pushes+=1
            if pushes==1: undo(w,two_)
            if pushes==2: rows(w,"before the release"); act()
        g.go(x)
    g.end(); w.log.append(f"# b made {pushes} pushes"); rows(w,"b ended")
def h1(w):
    "two drafts in one commit, DEC-3 taken, DEC-4 not; a third clone validates and LANDS between grant and release"
    def act(): w.validate("d"); w.land("d"); w.log.append("d files "+" ".join(sorted(f.name for f in (w.root/"d/docs/dec").glob("*"))))
    between(w,2,act); w.run("d","system","fetch"); w.run("d","check"); w.run("d","resolve","DEC-4"); w.run("b","check"); w.mint("a")
def h2(w):
    "the same with one draft"
    between(w,1,lambda:(w.validate("d"),w.land("d"))); w.run("d","system","fetch"); w.run("d","check"); w.run("b","check"); w.mint("a")
def h3(w):
    "a mint of two titles; another clone mints between"
    w.mint("a"); w.mint("a"); two_=w.head("dec"); w.mint("c"); w.rewind("dec",two_); w.run("b","system","fetch"); w.run("b","status"); w.log.clear(); g=Gate(w,"b",("mint","dec","tok901","--also","tok902")); p=0
    while (x:=g.at()):
        if x[:2]==("before","push"):
            p+=1
            if p==1: undo(w,two_)
            if p==2: rows(w,"before release"); w.mint("d2" if False else "a")
        g.go(x)
    g.end(); rows(w,"end"); w.mint("a"); w.run("b","check")
def h4(w):
    "a clone lacking the deleted head: an honest draft DEC-2 given before the purge, undone by an older head; a fresh clone validates its branch"
    w.mint("a"); pid=dr(w,"b","f","tok901 one"); w.push("b"); w.validate("b",commit=False); w.git("b","stash","-qu"); two_=w.head("dec"); w.mint("c"); w.purge("c"); w.git("c","push","-q","origin",f"{two_}:refs/tessera/alloc/dec"); w.redeclare("c"); w.log.clear()
    w.clone("d"); w.git("d","switch","-q","f"); w.validate("d"); w.validate("b"); rows(w,"end")
def h5(w):
    "the release push fails (offline): the same engine mints later, after a third clone validated and landed"
    two_,d=base(w,2); g=Gate(w,"b",("draft","stop","--digest",d)); p=0
    while (x:=g.at()):
        if x[:2]==("before","push"):
            p+=1
            if p==1: undo(w,two_)
            if p>=2: g.go(x,"fail"); continue
        g.go(x)
    g.end(); rows(w,"after the failure"); w.validate("d"); w.land("d"); rows(w,"d landed"); w.git("b","stash","-qu",check=False); w.mint("b","not"); w.mint("b","dec","tok999","--now"); w.git("b","switch","-q","main"); w.mint("b","dec"); rows(w,"end"); w.run("d","system","fetch"); w.run("d","check")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="abc")
