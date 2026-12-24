from t5 import *
import weave, cases
def tr2(w):
    "model 2: rewind, two mints land the same number on each history, unread; a reset joins both"
    pass
def tr4(w):
    "model 4: Local mode, purge, then a remote: the floor is not published"
    w.mint("a"); w.mint("a"); w.log.clear(); p=w.root/"a/.tessera/registries.toml"; full=p.read_text(); w.commit("a")
    p.write_text(config(["not"],None)); shutil.rmtree(w.root/"a/docs/dec"); w.commit("a"); w.button("a","dec","ledger","purge","dec")
    w.log.append("refs "+w.git("a","for-each-ref","refs/tessera"))
    p.write_text(config(w.keys)); w.commit("a"); w.git("a","push","-q","origin","main"); w.local=False
    w.word("a","setup","converge",answer="y"); w.log.append("remote "+w.git("r.git","for-each-ref","refs/tessera")); w.mint("a"); w.clone("b"); w.mint("b")
def tr4b(w):
    "same; another clone starts it on the remote"
    w.mint("a"); w.mint("a"); w.log.clear(); p=w.root/"a/.tessera/registries.toml"; w.commit("a")
    p.write_text(config(["not"],None)); shutil.rmtree(w.root/"a/docs/dec"); w.commit("a"); w.button("a","dec","ledger","purge","dec")
    p.write_text(config(w.keys)); w.commit("a"); w.git("a","push","-q","origin","main"); w.local=False
    w.clone("b"); w.word("b","setup","converge",answer="y"); w.mint("b"); w.pull("a"); w.mint("a")
def tr5(w):
    "model 5: a deleted ledger reset with too low a floor"
    w.mint("b"); w.mint("a"); w.mint("a"); w.delete("dec"); w.log.clear(); w.button("b","dec","ledger","reset","dec","--floor","1"); w.button("b","dec","ledger","reset","dec","--floor","2"); w.mint("b")
def tr6(w):
    "model 6: a citation, on another branch, of a draft that shares its id"
    part(w); w.log.clear(); a=dr(w,"a","f","tok801 cache"); b=dr(w,"b","g","tok802 shard"); w.validate("a")
    w.git("b","push","-q","origin","HEAD:g"); w.git("b","switch","-qc","h","origin/main"); w.file("b","docs/note.md","tok805 note",f"\nSee {b}.\n"); w.commit("b"); w.run("b","check"); w.run("b","sync"); w.run("b","fix"); w.log.append("NOTE "+(w.root/"b/docs/note.md").read_text())
def p4(w):
    "mark and view on two histories, then the ref deleted; which is put back"
    h=cases.lost_grants(w,(),3); w.rewind("dec",h[1]); w.mint("b"); w.mint("b"); w.mint("b"); w.log.clear(); w.git("a","fetch","-q","origin","+refs/tessera/alloc/dec:refs/tessera/fetched/origin/dec"); w.delete("dec"); w.run("a","setup","converge","--plan"); w.word("a","setup","converge",answer="y"); w.mint("a"); w.mint("a")
def p6(w):
    "one lacks a later retirement, or an adoption in a gap"
    w.hand("a","dec",20); w.git("a","add","-A"); w.run("a","adopt","docs/dec"); w.run("b","system","fetch"); w.hand("a","dec",10); w.git("a","add","-A"); w.run("a","adopt","docs/dec"); w.run("a","retire",next(r["id"] for r in w.reports),"--force","--now"); w.delete("dec"); w.log.clear()
    w.run("a","setup","converge","--plan"); w.run("b","setup","converge","--plan"); w.word("b","setup","converge",answer="y"); w.hand("b","dec",10); w.git("b","add","-A"); w.run("b","adopt","docs/dec","--plan"); w.run("b","adopt","docs/dec"); w.run("a","system","fetch")
def p7(w):
    "a file moved onto a held path"
    cases.two_loose(w); w.log.clear(); w.git("a","mv","docs/not/x.md","docs/not/y.md"); w.land("a","move"); w.run("a","sync"); w.run("a","resolve","NOT-2"); w.run("a","resolve","NOT-1"); w.run("a","check"); w.run("b","check")
def p9(w): 
    "claim from a branch with a commit"
    w.mint("a"); w.land("a"); w.hand("b","dec",7); w.land("b"); w.git("a","switch","-qc","f"); w.file("a","docs/x.md","tok900"); w.commit("a"); w.log.clear(); r=w.mint("a"); w.sh("a","git merge --ff-only origin/main && tessr adopt docs/dec --plan"); 
if __name__=="__main__":
  for f in sys.argv[1:]:
    run(globals()[f],**(dict(keys=("dec","not"),clones="a",local=True) if f.startswith("tr4") else dict(clones="ab")))
