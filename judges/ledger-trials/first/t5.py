from t2 import *
import cases
def part(w): cases.same_part(w)
def retitle(w,c,pid,new):
    f=next(p for p in (w.root/c/"docs").rglob("*.md") if pid in p.read_text().split("\n")[0]); t=f.read_text(); l=t.split("\n",1)
    f.write_text(re.sub(r"— .*","— "+new,l[0])+"\n"+l[1]); w.commit(c,"retitle"); w.log.append(f"# {c} retitles {pid}: {new}  ({f.name})")
def dr(w,c,branch,title):
    w.git(c,"switch","-qc",branch,"origin/main"); w.run(c,"draft","start"); r=w.run(c,"mint","dec",title); w.commit(c,"draft"); return re.search(r"DEC-draft-\S+",r.out)[0]
def p2(w):
    "two drafts one id, both first 'Decision', retitled apart"
    part(w); w.log.clear(); a=dr(w,"a","f","Decision"); b=dr(w,"b","g","Decision"); retitle(w,"a",a,"tok801 cache"); retitle(w,"b",b,"tok802 shard")
    w.validate("a"); w.validate("b")
def p5(w):
    "draft validated by b from the pushed branch, retitled, landed; then validated late from a's old branch"
    w.log.clear(); a=dr(w,"a","f","tok801 one"); w.push("a"); w.git("b","fetch","-q"); w.git("b","switch","-qc","f","origin/f"); w.validate("b")
    f=next((w.root/"b/docs/dec").glob("DEC-001*")); f.write_text(f.read_text().replace("tok801 one","tok803 other")); w.commit("b","retitle"); w.land("b","land"); w.log.append("landed: "+f.name)
    w.validate("a"); w.run("a","check")
def p5b(w):
    "same, retitled and renamed as its title says"
    w.log.clear(); a=dr(w,"a","f","tok801 one"); w.push("a"); w.git("b","fetch","-q"); w.git("b","switch","-qc","f","origin/f"); w.validate("b")
    f=next((w.root/"b/docs/dec").glob("DEC-001*")); g=f.with_name("DEC-001-tok803-other.md"); g.write_text(f.read_text().replace("tok801 one","tok803 other")); f.unlink(); w.commit("b","retitle"); w.run("b","relink","DEC-1",str(g.relative_to(w.root/"b"))); w.land("b","land"); w.run("b","sync")
    w.validate("a")
def b1(w):
    "builder 1: two draft lines with one id in one tree after a union merge, citation"
    part(w); w.log.clear()
    for c,n in (("a","wip"),("b","wip")):
        w.git(c,"switch","-qc",c+"1","origin/main"); w.run(c,"draft","start"); t={"a":"tok801 cache","b":"tok802 shard"}[c]; r=w.run(c,"mint","wip",t); w.file(c,f"docs/note-{c}.md",f"note {c}",f"cites {re.search(r'WIP-draft-[0-9a-f]+-[0-9]+',r.out+(w.root/c/'.tessera/moves').read_text())[0]}\n"); w.commit(c,"d"); w.push(c)
    w.git("a","fetch","-q"); (w.root/"a/.git/info/attributes").write_text("* merge=union\n"); w.git("a","merge","-q","--no-edit","origin/b1",check=False)
    w.log.append(w.git("a","status","--short")+"\nMOVES\n"+(w.root/"a/.tessera/moves").read_text()+(w.root/"a/docs/wip.md").read_text())
    w.run("a","check"); w.validate("a")
    w.log.append("AFTER\n"+(w.root/"a/docs/wip.md").read_text()+"".join(f.name+": "+f.read_text() for f in (w.root/"a/docs").glob("note*")))
    w.run("a","check"); w.run("a","resolve","WIP-1"); w.run("a","resolve","WIP-2")
def b2(w):
    "builder 2: the landed document is moved on main, the draft validated late from the old branch"
    w.log.clear(); a=dr(w,"a","f","tok801 one"); w.push("a"); w.git("b","fetch","-q"); w.git("b","switch","-qc","f","origin/f"); w.validate("b"); w.land("b","land")
    f=next((w.root/"b/docs/dec").glob("DEC-001*")); w.git("b","mv",str(f.relative_to(w.root/"b")),"docs/dec/DEC-001-renamed.md"); w.land("b","moved"); w.run("b","sync")
    w.validate("a"); w.run("a","check")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],clones="ab",keys=("dec","not","wip"))
