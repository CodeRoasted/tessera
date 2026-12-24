from t7 import *
def loc(w):
    w.mint("a"); w.commit("a"); w.mint("a"); next((w.root/"a/docs/dec").glob("DEC-002*")).unlink(); w.log.clear()
    p=w.root/"a/.tessera/registries.toml"; p.write_text(config(["not"],None)); shutil.rmtree(w.root/"a/docs/dec"); w.commit("a"); w.button("a","dec","ledger","purge","dec")
    p.write_text(config(w.keys)); w.commit("a"); w.git("a","push","-q","origin","main"); w.local=False; w.log.clear()
def l4a(w): 
    "DEC-2 given in Local mode, never committed; purged; a remote; the same clone starts it"
    loc(w); w.word("a","setup","converge",answer="y"); w.log.append("remote "+w.git("r.git","for-each-ref","refs/tessera")); w.mint("a"); w.clone("b"); w.mint("b")
def l4b(w):
    "another clone starts it"
    loc(w); w.clone("b"); w.word("b","setup","converge",answer="y"); w.mint("b"); w.pull("a"); w.mint("a")
def l4c(w):
    "a cleared Local mode"
    w.mint("a"); w.commit("a"); w.mint("a"); next((w.root/"a/docs/dec").glob("DEC-002*")).unlink(); w.clear("a"); w.log.append("a "+w.git("a","for-each-ref","refs/tessera"))
    p=w.root/"a/.tessera/registries.toml"; p.parent.mkdir(exist_ok=True); p.write_text(config(w.keys)); w.commit("a"); w.git("a","push","-q","origin","main"); w.local=False
    w.word("a","setup","converge",answer="y"); w.mint("a")
def tr1w(w):
    "trace 1 in flight: a's mint fetched before the purge, pushes after the undo"
    w.mint("a"); w.mint("a"); two=w.head("dec"); w.mint("b"); w.rewind("dec",two); w.run("c","system","fetch"); w.log.clear()
    def mid():
        w.purge("b"); w.redeclare("b"); w.git("b","push","-q","origin",f"{two}:refs/tessera/alloc/dec")
    weave.held(w,"c",("mint","dec","tok900"),"push",mid)
def tr1x(w):
    "the same for an adoption and a validation in flight"
    w.mint("a"); w.mint("a"); two=w.head("dec"); w.mint("b"); w.rewind("dec",two); w.file("c","docs/dec/loose.md","tok901"); w.git("c","add","-A"); w.log.clear()
    def mid():
        w.purge("b"); w.redeclare("b"); w.git("b","push","-q","origin",f"{two}:refs/tessera/alloc/dec")
    weave.held(w,"c",("adopt","docs/dec/loose.md"),"push",mid)
def tr2(w):
    "rewind; a mint of a and one of b land the same number on two histories, their read-backs held; a reset joins both"
    w.mint("a"); one=w.head("dec"); w.run("b","system","fetch"); w.run("c","system","fetch"); w.log.clear()
    def after_a():
        two=w.head("dec"); w.run("c","system","fetch"); w.rewind("dec",one); w.mint("b"); w.run("c","system","fetch"); w.button("c","dec","ledger","reset","dec")
    weave.held(w,"a",("mint","dec","tok902"),"push",after_a,when="after")
    w.log.append("ROWS "+w.git("r.git","show","refs/tessera/alloc/dec:entries")); w.mint("a")
if __name__=="__main__":
  for f in sys.argv[1:]:
    run(globals()[f],**(dict(keys=("dec","not"),clones="a",local=True) if f.startswith("l4") else dict(clones="abc")))
