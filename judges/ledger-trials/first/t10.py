from t7 import *
def pub(w):
    w.mint("a"); p=w.root/"a/.tessera/registries.toml"; p.write_text(config(w.keys)); w.git("a","add","-A"); w.git("a","commit","-qm","remote"); w.git("a","push","-q","origin","main"); w.local=False
    w.run("a","setup","converge"); w.clone("b"); w.mint("b"); w.log.clear()
def l_fork(w):
    "published; then a's origin is set to a fork without ledgers"
    pub(w); w.git(w.root,"clone","-q","--bare","r.git","m.git"); w.hook("m.git"); w.git("a","remote","set-url","origin",str(w.root/"m.git")); w.mint("a"); w.log.append("fork: "+w.git("m.git","for-each-ref","refs/tessera")); w.mint("b")
def l_purged(w):
    "published; b purges; a mints from its old config branch, then after a new declaration"
    pub(w); w.keys=("dec","not"); w.purge("b"); w.log.append("remote "+w.git("r.git","for-each-ref","refs/tessera")); w.redeclare("b"); w.mint("a"); w.log.append("remote "+w.git("r.git","for-each-ref","refs/tessera")); w.mint("a")
def l_rewind(w):
    "published at 1, b went to 2, remote rewound to 1: a pushes first?"
    pub(w); w.run("a","system","fetch"); one=w.git("a","rev-parse","refs/tessera/alloc/dec"); w.rewind("dec",one); w.mint("a")
def rst(w):
    "a reset raised the counter to 2; DEC-3 given; the ref rewound to before; the reset ref stands on the remote"
    w.mint("a"); one=w.head("dec"); w.button("a","dec","ledger","reset","dec","--floor","2"); w.mint("a"); w.log.clear(); w.rewind("dec",one); w.log.append("remote "+w.git("r.git","for-each-ref","refs/tessera")); w.mint("b"); w.mint("b")
def rst2(w):
    for _ in range(3): two=w.head("dec"); w.mint("a")
    w.button("a","dec","ledger","reset","dec","--floor","5"); w.log.clear(); w.rewind("dec",two); w.mint("b")
def repl(w):
    "DEC-2 landed, then removed; rewound to 1; d's history grafted by a replace ref"
    h=cases.lost_grants(w,(2,),2); next((w.root/"a/docs/dec").glob("DEC-002-*")).unlink(); w.land("a","remove"); w.rewind("dec",h[1]); w.clone("d"); w.log.clear(); w.mint("d","dec","tok800")
    tip=w.git("d","rev-parse","origin/main"); w.git("d","replace","--graft",tip); w.stop("d"); w.mint("d","dec","tok801")
def repl2(w):
    "the ledger deleted, DEC-2 landed after the declaration; a replace ref hides it"
    h=cases.lost_grants(w,(2,),2); w.delete("dec"); w.clone("d"); w.log.clear(); w.mint("d","dec","tok800"); par=w.git("d","rev-list","--max-parents=0","origin/main"); tip=w.git("d","rev-parse","origin/main")
    c=w.git("d","commit-tree",par+"^{tree}","-m","x"); w.git("d","replace",tip,c); w.stop("d"); w.run("d","setup","converge","--plan"); w.mint("d","dec","tok801")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],**(dict(keys=("dec","not") if f=="l_purged" else ("dec",),clones="a",local=True) if f.startswith("l_") else dict(clones="ab")))
