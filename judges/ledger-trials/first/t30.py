from t26 import *
def n2(w, gc=False, proto=None, bogus=None, third=False, end="purge", restart=False):
    "honest DEC-2 of b (validated, not landed); S lost to b"
    w.mint("a"); pid=dr(w,"b","f","tok901 one"); w.push("b"); w.validate("b",commit=False); w.git("b","stash","-qu"); two_=w.head("dec"); w.mint("c"); S=w.head("dec"); (w.purge if end=="purge" else w.clear)("c"); w.git("c","push","-q","origin",f"{two_}:refs/tessera/alloc/dec"); w.redeclare("c")
    if gc: w.git("r.git","reflog","expire","--expire=now","--all"); w.git("r.git","gc","-q","--prune=now"); w.log.append("S on the remote: "+repr(w.git("r.git","cat-file","-t",S,check=False)))
    if proto is not None: w.git("b","config","protocol.version",str(proto))
    if bogus: bogus(w,S)
    w.log.clear(); w.validate("b"); w.run("b","sync","--plan"); w.run("b","check"); rows(w,"end"); return S
def n2gc(w):
    S=n2(w,gc=True); w.log.append("#### the way it names"); w.git("c","fetch","-q","origin","f"); w.git("c","switch","-qc","f","FETCH_HEAD"); w.run("c","draft","stop","--plan"); w.validate("c"); rows(w,"c")
def n2v0(w): n2(w,proto=0)
def n2v1(w): n2(w,proto=1)
def n2clear(w): n2(w,end="clear")
def nonledger(w,S):
    "the floor's purged line names a commit that is no Ledger (main's)"
    f=w.git("r.git","rev-parse","refs/tessera/floor/DEC"); m=w.git("r.git","rev-parse","main"); g=w.root/"r.git"
    text=w.git("r.git","show","refs/tessera/floor/DEC:purged").replace(S,m)+"\n"; b=w.git("r.git","hash-object","-w","--stdin",inp=text); tree="\n".join(l if not l.endswith("\tpurged") else f"100644 blob {b}\tpurged" for l in w.git("r.git","ls-tree",f).splitlines())+"\n"
    t=w.git("r.git","mktree",inp=tree); c=w.git("r.git","commit-tree",t,"-p",f,"-m","forged"); w.git("r.git","update-ref","refs/tessera/floor/DEC",c)
def n2non(w): n2(w,bogus=nonledger)
def blob(w,S):
    f=w.git("r.git","rev-parse","refs/tessera/floor/DEC"); m=w.git("r.git","hash-object","-w","--stdin",inp="x")
    text=w.git("r.git","show","refs/tessera/floor/DEC:purged").replace(S,m)+"\n"; b=w.git("r.git","hash-object","-w","--stdin",inp=text); tree="\n".join(l if not l.endswith("\tpurged") else f"100644 blob {b}\tpurged" for l in w.git("r.git","ls-tree",f).splitlines())+"\n"
    t=w.git("r.git","mktree",inp=tree); c=w.git("r.git","commit-tree",t,"-p",f,"-m","forged"); w.git("r.git","update-ref","refs/tessera/floor/DEC",c)
def n2blob(w): n2(w,bogus=blob)
def older(w,S):
    "two heads: an older purge that S' and a newer... the first deleted head is one b holds, the second it lacks"
def n2two(w):
    "two purges: b holds the first deleted head and lacks the second"
    w.mint("a"); pid=dr(w,"b","f","tok901 one"); w.push("b"); one=w.head("dec"); w.run("b","system","fetch"); w.purge("a"); w.git("a","push","-q","origin",f"{one}:refs/tessera/alloc/dec"); w.redeclare("a"); w.facts.pop("config"); w.git("b","fetch","-q","origin","main"); w.git("b","merge","-q","--no-edit","FETCH_HEAD"); w.push("b"); w.validate("b",commit=False); w.git("b","stash","-qu"); two_=w.head("dec"); w.pull("c"); w.mint("c"); w.purge("c"); w.git("c","push","-q","origin",f"{two_}:refs/tessera/alloc/dec"); w.redeclare("c"); w.log.clear(); w.validate("b"); rows(w,"end"); w.mint("a")
def off(w):
    "the fetch by id fails once (network)"
    def b(w,S): w.fault("b","fail","--refmap=")
    n2(w,bogus=b); w.unfault("b"); w.validate("b"); rows(w,"again")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="abc",keys=("dec","not","wip"))
