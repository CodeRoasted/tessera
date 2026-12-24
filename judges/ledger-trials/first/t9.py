from t7 import *
import t8
def b5(w):
    "validation over dec, not, wip; between fetch and push another clone mints in not, lands a hand number in dec"
    w.mint("a"); w.land("a"); w.drafting("b","f"); w.mint("b"); w.mint("b","not"); w.mint("b","wip"); w.commit("b"); r=w.run("b","draft","stop","--plan"); d=re.search(r"^digest (\w+)",r.out,re.M)[1]; w.log.clear()
    def mid(): w.mint("a","not"); w.hand("a","dec",2); w.land("a")
    weave.held(w,"b",("draft","stop","--digest",d),"push",mid); w.log.append("DEC "+w.git("r.git","show","refs/tessera/alloc/dec:entries")+"\nNOT "+w.git("r.git","show","refs/tessera/alloc/not:entries")+"\nWIP "+w.git("r.git","show","refs/tessera/alloc/wip:entries")+"\nfiles "+" ".join(sorted(f.name for f in (w.root/"b/docs").rglob("*.md")))+"\n"+w.git("b","status","--short"))
    w.validate("b"); w.run("b","check")
    w.log.append("files "+" ".join(sorted(f.name for f in (w.root/"b/docs").rglob("*.md"))))
def b5p(w):
    "the same, a purge of dec undone meanwhile"
    w.mint("a"); w.mint("a"); two=w.head("dec"); w.mint("c"); w.rewind("dec",two); w.drafting("b","f"); w.mint("b"); w.mint("b","not"); w.commit("b"); r=w.run("b","draft","stop","--plan"); d=re.search(r"^digest (\w+)",r.out,re.M)[1]; w.log.clear()
    def mid(): w.purge("c"); w.redeclare("c"); w.git("c","push","-q","origin",f"{two}:refs/tessera/alloc/dec")
    weave.held(w,"b",("draft","stop","--digest",d),"push",mid)
def b5r(w):
    "a wip key taken and not rewound meanwhile"
    w.mint("a","not"); one=w.head("not"); w.mint("a","not"); w.run("b","system","fetch"); w.drafting("b","f"); w.mint("b"); w.mint("b","not"); w.run("b","mint","wip","tok900 login"); w.commit("b"); r=w.run("b","draft","stop","--plan"); d=re.search(r"^digest (\w+)",r.out,re.M)[1]; w.log.clear()
    def mid(): w.run("c","mint","wip","tok900, login"); w.rewind("not",one)
    weave.held(w,"b",("draft","stop","--digest",d),"push",mid)
    w.log.append("\n".join(k+" "+w.git("r.git","show",f"refs/tessera/alloc/{k}:entries") for k in ("dec","not","wip")))
def p10(w):
    "a clone restored from a backup: marks and view as of DEC-1; remote rewound to 1"
    w.mint("a"); one=w.head("dec"); w.stop("a"); git=w.root/"a/.git"; shutil.copytree(git,w.root/"saved",symlinks=True); w.mint("a"); w.rewind("dec",one); w.stop("a"); w.log.clear()
    shutil.rmtree(git); shutil.copytree(w.root/"saved",git,symlinks=True); (git/"tessera/engine.lock").unlink(missing_ok=True); w.mint("a")
def b1v(w):
    "a validated alone first; then the union-merged tree with both lines is validated by b"
    part(w); w.log.clear(); n={}
    for c in "ab":
        w.git(c,"switch","-qc",c+"1","origin/main"); w.run(c,"draft","start"); t={"a":"tok801 cache","b":"tok802 shard"}[c]; w.run(c,"mint","wip",t); pid=re.search(r'WIP-draft-[0-9a-f]+-[0-9]+',(w.root/c/'.tessera/moves').read_text())[0]; w.file(c,f"docs/note-{c}.md",f"note {c}",f"cites {pid}\n"); w.commit(c,"d"); w.push(c)
    w.git("b","fetch","-q"); (w.root/"b/.git/info/attributes").write_text("* merge=union\n"); w.git("b","merge","-q","--no-edit","origin/a1",check=False); w.commit("b","merge")
    w.validate("a"); w.validate("b"); w.log.append("b "+"".join(f.name+": "+f.read_text() for f in (w.root/"b/docs").glob("note*"))+(w.root/"b/docs/wip.md").read_text()+w.git("r.git","show","refs/tessera/alloc/wip:entries")); w.run("b","check")
def b1d(w):
    "same id, adopted files of a directory registry, both lines in one tree, one cited"
    part(w); w.log.clear()
    for c in "ab":
        w.git(c,"switch","-qc",c+"1","origin/main"); w.run(c,"draft","start"); w.file(c,f"docs/not/{c}x.md",{"a":"tok801","b":"tok802"}[c]); w.git(c,"add","-A"); w.run(c,"adopt",f"docs/not/{c}x.md"); m=(w.root/c/".tessera/moves").read_text(); pid=re.search(r"NOT-draft-\S+",m)[0]; w.file(c,f"docs/note-{c}.md",f"note {c}",f"cites {pid}\n"); w.commit(c,"d"); w.push(c)
    w.git("b","fetch","-q"); (w.root/"b/.git/info/attributes").write_text("* merge=union\n"); w.git("b","merge","-q","--no-edit","origin/a1",check=False); w.commit("b","merge")
    w.run("b","check"); w.validate("b"); w.log.append("b "+"".join(f.name+": "+f.read_text() for f in (w.root/"b/docs").glob("note*"))+w.git("r.git","show","refs/tessera/alloc/not:entries")); w.run("b","check")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="abc",keys=("dec","not","wip"))
