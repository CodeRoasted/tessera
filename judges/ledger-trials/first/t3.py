from t2 import *
def undo_c_plan(w):
    """no rewind: a at 2 idle, b given 3 and purges; c, one behind, pulls the new declaration and asks a reset plan"""
    w.mint("a"); w.mint("a"); w.run("c","system","fetch"); w.mint("b"); w.purge("b"); w.redeclare("b"); w.log.clear()
    w.pull("c"); r=w.run("c","ledger","reset","dec","--plan"); p=push_of(r)
    if p: w.sh("c",p)
    w.log.append("REFS "+w.git("r.git","for-each-ref","refs/tessera"))
    w.mint("a")
def undo_clear(w):
    w.mint("a"); w.mint("a"); two=w.head("dec"); w.mint("b"); w.rewind("dec",two); w.clear("b"); w.redeclare("b"); w.log.clear()
    w.pull("c"); r=w.run("b","ledger","reset","dec","--plan"); p=push_of(r)
    if p: w.sh("b",p)
    else: w.git("b","push","-q","origin",f"{two}:refs/tessera/alloc/dec")
    w.log.append("REFS "+w.git("r.git","for-each-ref","refs/tessera"))
    w.mint("a")
def validation_after_undo(w):
    "control: an adoption and validation of a and a mint of c, which fetch first"
    w.mint("a"); w.mint("a"); w.mint("b"); w.rewind("dec",w.git("r.git","rev-parse","refs/tessera/alloc/dec^")); 
    two=w.head("dec"); w.purge("b"); w.redeclare("b"); w.log.clear(); w.git("b","push","-q","origin",f"{two}:refs/tessera/alloc/dec")
    w.stop("a"); w.run("c","mint","dec","tok900")
def reviewer_purge(w):
    for _ in range(3): two=w.head("dec"); w.mint("a")
    w.rewind("dec",two); w.log.clear(); w.purge("a"); w.git("a","push","-q","origin",f"{two}:refs/tessera/alloc/dec"); w.redeclare("a"); w.mint("a"); w.mint("a"); w.mint("b")
def reviewer_clear(w):
    for _ in range(3): two=w.head("dec"); w.mint("a")
    w.rewind("dec",two); w.log.clear(); w.clear("a"); w.git("a","push","-q","origin",f"{two}:refs/tessera/alloc/dec"); w.redeclare("a"); w.mint("a"); w.mint("a"); w.mint("b")
for f in sys.argv[1:]: run(globals()[f],clones="abc")
