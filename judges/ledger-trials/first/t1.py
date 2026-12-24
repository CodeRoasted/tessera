from base import *
def trace1(w):
    # a=clone1 idle after 2; b= clone2 given 3; c saw 2
    w.mint("a"); w.mint("a"); w.run("c","system","fetch"); two=w.head("dec")
    w.mint("b"); w.purge("b")
    r=w.redeclare("b")
    # c undoes the purge as the purge prints: push its own newest head
    print("---c's view", w.git("c","for-each-ref","refs/tessera"))
    r=w.run("c","ledger","reset","dec","--plan")
    w.git("c","push","-q","origin",f"{two}:refs/tessera/alloc/dec")
    w.log.append("floor: "+w.git("r.git","for-each-ref","refs/tessera"))
    w.mint("a"); w.mint("a")
def trace1b(w):
    # rewound below, purged -> printed push itself
    w.mint("a"); w.mint("a"); w.run("c","system","fetch"); two=w.head("dec")
    w.mint("b"); w.rewind("dec",two); r=w.purge("b"); w.redeclare("b")
    w.git("c","push","-q","origin",f"{two}:refs/tessera/alloc/dec")
    w.mint("a"); w.mint("a")
for f in (sys.argv[1:] or ["trace1","trace1b"]): run(globals()[f],clones="abc")
