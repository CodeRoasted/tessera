from t2 import *
import cases
def p1(w):
    "published from Local mode, then deleted; a restarts and mints"
    w.mint("a"); p=w.root/"a/.tessera/registries.toml"; p.write_text(config(w.keys)); w.git("a","add","-A"); w.git("a","commit","-qm","remote"); w.git("a","push","-q","origin","main"); w.local=False
    w.run("a","setup","converge"); w.clone("b"); w.mint("b"); w.log.append("a refs "+w.git("a","for-each-ref","refs/tessera")); w.delete("dec")
    w.mint("a"); w.run("a","setup","converge"); w.run("a","setup","converge","--plan"); w.mint("a")
    # marks rebuilt / fresh state
    w.run("a","system","fetch","--rebuild-marks"); w.run("a","setup","converge"); w.mint("a"); w.mint("b")
def p1b(w):
    "as p1, but a's ledger publication then local ref kept, a never fetches since; and a copy with no runtime dir"
    w.mint("a"); p=w.root/"a/.tessera/registries.toml"; p.write_text(config(w.keys)); w.git("a","add","-A"); w.git("a","commit","-qm","remote"); w.git("a","push","-q","origin","main"); w.local=False
    w.run("a","setup","converge"); w.clone("b"); w.mint("b"); w.delete("dec")
    w.stop("a"); shutil.rmtree(w.root/"a/.git/tessera"); w.log.append("# a's .git/tessera removed (runtime state)")
    w.run("a","setup","converge"); w.mint("a")
def p3(w):
    "reset --floor 3 after loss, a hand file states 2"
    cases.lost_grants(w,(),3); w.delete("dec"); w.stop("a"); shutil.rmtree(w.root/"a"); w.names.remove("a"); w.log.clear()
    w.button("b","dec","ledger","reset","dec","--floor","3"); f=w.hand("b","dec",2); w.git("b","add","-A"); w.run("b","adopt",f,"--plan"); w.run("b","adopt",f)
def p3b(w):
    "same below a purge floor undone, and below a plain gap: DEC-2 was given, never landed, counter 3, a file by hand states 2 with row active"
    w.mint("b"); w.mint("a"); w.mint("a"); w.log.clear(); w.run("b","system","fetch"); f=w.hand("b","dec",2); w.git("b","add","-A"); w.run("b","adopt",f)
def p3c(w):
    "floor from a purge at 3, dec restarted, hand file DEC-2"
    w.mint("a"); w.mint("a"); w.mint("a"); w.purge("a"); w.redeclare("a"); w.log.clear(); w.word("a","setup","converge",answer="y"); w.pull("b")
    for x in (w.root/"b/docs/dec").glob("*"): x.unlink()
    f=w.hand("b","dec",2); w.git("b","add","-A"); w.run("b","adopt",f)
if __name__=="__main__":
  for f in sys.argv[1:]:
    run(globals()[f],**(dict(keys=("dec",),clones="a",local=True) if f.startswith("p1") else dict(clones="ab")))
