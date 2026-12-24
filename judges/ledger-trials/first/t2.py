from base import *
def nx(r): return "\n".join(r.nexts)
def push_of(r):
    m=re.search(r"git push [^;\n]*",r.out+r.err); return m and m[0]
def undo_printed(w):
    """rewound to 2, purge by b (its mark at 3), undone by the lines printed, a idle"""
    w.mint("a"); w.mint("a"); two=w.head("dec"); w.mint("b"); w.rewind("dec",two)
    w.log.clear()
    r=w.purge("b"); w.redeclare("b")
    m=re.search(r"then (tessr ledger reset .*)",r.out); 
    x=w.sh("b",m[1])
    p=push_of(x)
    if p: w.sh("b",p)
    else:
        d=re.findall(r"^digest (\w+)",x.out,re.M)
        a=m[1].split()[1:]; a.remove("--plan"); w.run("b",*a,"--confirm","dec","--digest",d[-1])
    w.log.append("REFS "+w.git("r.git","for-each-ref","refs/tessera"))
    w.mint("a"); w.mint("a")
def undo_terminal(w):
    """not rewound: c, one behind, puts it back at its terminal"""
    w.mint("a"); w.mint("a"); w.run("c","system","fetch"); w.mint("b"); w.purge("b"); w.redeclare("b")
    w.log.clear()
    r=w.word("c","setup","converge",answer="y")
    w.log.append("REFS "+w.git("r.git","for-each-ref","refs/tessera"))
    w.pull("c"); r=w.run("c","ledger","reset","dec","--plan"); p=push_of(r)
    if p: w.sh("c",p)
    w.log.append("REFS "+w.git("r.git","for-each-ref","refs/tessera"))
    w.mint("a")
fs=sys.argv[1:]
if __name__=="__main__":
  for f in fs: run(globals()[f],clones="abc")
