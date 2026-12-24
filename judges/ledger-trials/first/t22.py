from t20 import *
def idle(w,key):
    "trace 1 for a table keyed by its text and for names, over a clear; push first and then a held validation"
    for _ in range(2): w.mint("a",key)
    two_=w.head(key); w.mint("c",key); w.rewind(key,two_); w.git("b","fetch","-q"); w.run("b","system","fetch"); w.drafting("b","f"); w.mint("b",key); w.mint("b","not"); w.commit("b"); r=w.run("b","draft","stop","--plan"); d=re.search(r"^digest (\w+)",r.out,re.M)[1]; w.run("b","status"); w.log.clear()
    def und(): w.clear("c"); w.redeclare("c"); [w.git("c","push","-q","origin",f"{s}:refs/tessera/alloc/{k}",check=False) for k,s in heads.items()]
    heads={k:w.head(k) for k in w.keys}; heads[key]=two_
    weave.held(w,"b",("draft","stop","--digest",d),"push",und); w.log.append("b tree "+w.git("b","status","--short")); w.run("b","check"); w.run("a","mint",key,"tok777 thing"); 
    w.log.append("ROWS "+w.git("r.git","show",f"refs/tessera/alloc/{key}:entries")+"\nNAMES "+w.git("r.git","show",f"refs/tessera/alloc/{key}:names",check=False)); w.run("a","check"); w.run("b","sync"); w.mint("c",key)
def rows_(w): idle(w,"wip")
def names(w): idle(w,"lexicon")
def lp(w, other):
    "Local mode, DEC-1..2 unlanded, purged; the remote already holds something at floor/DEC or cleared"
    for _ in range(2): w.mint("a")
    w.commit("a","x") if False else None
    p=w.root/"a/.tessera/registries.toml"; p.write_text(config(["not"],None)); shutil.rmtree(w.root/"a/docs/dec"); w.commit("a"); w.button("a","dec","ledger","purge","dec"); p.write_text(config(w.keys)); w.commit("a"); w.git("a","push","-q","origin","main"); w.git("a","remote","set-head","origin","--auto"); w.local=False; w.log.clear(); other(w)
    w.word("a","setup","converge",answer="y"); w.log.append("own "+w.git("a","for-each-ref","refs/tessera")+"\nremote "+w.git("r.git","for-each-ref","refs/tessera")); w.mint("a"); w.run("a","setup","converge")
def bad(w):
    "an unreadable floor on the remote"
    def o(w): w.git("a","push","-q","origin","HEAD:refs/tessera/floor/DEC")
    lp(w,o); w.git("r.git","update-ref","-d","refs/tessera/floor/DEC"); w.word("a","setup","converge",answer="y"); w.log.append("remote "+w.git("r.git","for-each-ref","refs/tessera")); w.mint("a")
def refused(w):
    "the remote refuses refs/tessera/floor: does the Ledger start all the same?"
    def o(w): h=w.root/"r.git/hooks/update"; h.write_text('#!/bin/sh\ncase $1 in refs/tessera/floor/*) echo no floors >&2; exit 1;; esac\n'); h.chmod(0o755)
    lp(w,o)
def moved(w):
    "the publishing engine is killed after the push landed"
    def o(w): w.fault("a","stopafter","push"); w.word("a","setup","converge",answer="y"); w.unfault("a"); w.log.append("own "+w.git("a","for-each-ref","refs/tessera")+"\nremote "+w.git("r.git","for-each-ref","refs/tessera"))
    lp(w,o)
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],**(dict(keys=("dec","not"),clones="a",local=True) if f in("bad","refused","moved") else dict(clones="abc",keys=("dec","not","wip","lexicon"))))
