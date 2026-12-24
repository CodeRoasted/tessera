from t13 import *
from t5 import part,dr,retitle
def L1(w):
    part(w); a=dr(w,"a","f","Decision"); w.validate("a"); b=dr(w,"b","g","Decision"); retitle(w,"b",b,"tok802 shard"); w.log.clear(); w.commit("b"); w.run("b","draft","stop","--plan")
    w.run("b","mint","dec","tok802 shard","--provisional"); next((w.root/"b/docs/dec").glob(f"{b}*")).unlink(); w.validate("b"); w.run("b","check")
def L2(w):
    cases.lost_grants(w,(),4); w.delete("dec"); w.button("b","dec","ledger","reset","dec","--floor","5"); w.log.clear()
    f=w.hand("b","dec",3); w.git("b","add","-A"); w.run("b","adopt",f,"--plan"); w.run("b","adopt",f); g=w.hand("b","dec",5); w.git("b","add","-A"); w.run("b","adopt",g); w.mint("b")
def hist(w):
    h=cases.lost_grants(w,(),3); w.rewind("dec",h[1]); [w.mint("b") for _ in range(3)]
def L3(w):
    "the advice: tessr said another history; the ref then goes; answer no, reset with a floor"
    hist(w); w.log.clear(); w.run("a","system","fetch"); w.delete("dec"); w.word("a","setup","converge",answer="n"); w.button("a","dec","ledger","reset","dec","--floor","9"); w.mint("a"); w.run("b","system","fetch"); w.run("b","ledger","reset","dec","--plan"); w.button("b","dec","ledger","reset","dec"); w.mint("b"); w.run("a","system","fetch"); w.run("a","check"); w.run("b","check")
def L3p(w):
    "git pruned the mark's commit"
    hist(w); w.log.clear(); w.run("a","system","fetch"); w.stop("a"); mark=re.search(r'"ledger": *"(\w+)"',(w.root/"a/.git/tessera/high-water.json").read_text()); w.log.append((w.root/"a/.git/tessera/high-water.json").read_text()+w.git("a","for-each-ref","refs/tessera")); w.git("a","reflog","expire","--expire=now","--all"); w.git("a","gc","-q","--prune=now"); w.delete("dec"); w.log.append("mark commit: "+w.git("a","cat-file","-t",mark[1],check=False)); w.run("a","setup","converge","--plan"); w.word("a","setup","converge",answer="y"); w.log.append("remote "+w.git("r.git","for-each-ref","refs/tessera/alloc/dec")); w.mint("a"); w.mint("b")
def L4(w):
    two(w); w.log.append("#### ADVICE")
    for c,t in (("a","901"),("b","902")):
        f=next((w.root/c/"docs/dec").glob(f"DEC-002-tok{t}.md")); g=f.with_name(f"tok{t}.md"); g.write_text(re.sub(r"DEC-0*2 — ","",f.read_text())); f.unlink(); w.git(c,"add","-A"); w.run(c,"adopt",f"docs/dec/tok{t}.md","--plan"); w.run(c,"adopt",f"docs/dec/tok{t}.md"); w.commit(c); w.run(c,"check")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="abc")
