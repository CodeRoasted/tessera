from t22 import *
def h6(w):
    "an adoption of DEC-3 and DEC-5 by hand and a loose file, floor 3 arrives in flight"
    w.mint("a"); w.mint("a"); two_=w.head("dec"); w.mint("c"); w.rewind("dec",two_); w.run("b","system","fetch"); w.hand("b","dec",3); w.hand("b","dec",5); w.file("b","docs/dec/loose.md","tok700"); w.git("b","add","-A"); w.run("b","status"); w.log.clear()
    weave.held(w,"b",("adopt","docs/dec"),"push",lambda:undo(w,two_)); rows(w,"end"); w.run("b","adopt","docs/dec/loose.md"); f=next((w.root/"b/docs/dec").glob("DEC-005*")).name; w.run("b","adopt","docs/dec/"+f); w.mint("a"); rows(w,"end2"); w.run("b","check")
def localrepo(w,name,n,end):
    d=w.root/name; w.git(w.root,"init","-q",name); w.names.append(name); (d/".tessera").mkdir(); (d/".tessera/registries.toml").write_text(config(("dec","not"),None)); w.git(name,"add","-A"); w.git(name,"commit","-qm","c"); w.word(name,"setup","converge",answer="y"); w.git(name,"add","-A"); w.git(name,"commit","-qm","c2",check=False)
    for _ in range(n): w.mint(name)
    for f in (d/"docs/dec").glob("DEC*"): f.unlink()
    if end=="purge":
        (d/".tessera/registries.toml").write_text(config(("not",),None)); w.git(name,"add","-A"); w.git(name,"commit","-qm","w"); w.button(name,"dec","ledger","purge","dec")
    else:
        w.button(name,"t","setup","clear"); w.git(name,"add","-A"); w.git(name,"commit","-qm","clear"); w.button(name,name,"setup","clear")
def pub(w,name):
    (w.root/name/".tessera").mkdir(exist_ok=True); (w.root/name/".tessera/registries.toml").write_text(config(("dec","not"))); w.git(name,"remote","add","origin",str(w.root/"r.git"),check=False); w.git(name,"add","-A"); w.git(name,"commit","-qm","remote",check=False); w.git(name,"push","-q","-f","origin","HEAD:main"); w.git(name,"fetch","-q","origin"); w.git(name,"remote","set-head","origin","--auto")
def show_(w,t): w.log.append(f"{t} remote "+w.git("r.git","for-each-ref","--format=%(refname) %(objectname:short)","refs/tessera")+"\ncounters "+w.git("r.git","show","refs/tessera/cleared:counters",check=False)+" | cleared "+w.git("r.git","show","refs/tessera/cleared:cleared",check=False)+" | floor "+w.git("r.git","show","refs/tessera/floor/DEC:counter",check=False)+" purged "+w.git("r.git","show","refs/tessera/floor/DEC:purged",check=False))
def merge(w,n1,e1,n2,e2):
    localrepo(w,"p",n1,e1); localrepo(w,"q",n2,e2); w.log.clear(); pub(w,"p"); w.word("p","setup","converge",answer="n"); show_(w,"after p"); pub(w,"q"); w.word("q","setup","converge",answer="n"); show_(w,"after q"); w.word("q","setup","converge",answer="y"); w.mint("q"); w.clone("z"); w.mint("z"); w.word("p","setup","converge",answer="n"); show_(w,"p again")
def m1(w): merge(w,3,"clear",1,"clear")
def m2(w): merge(w,1,"clear",3,"clear")
def m3(w): merge(w,3,"clear",2,"purge")
def m4(w): merge(w,1,"purge",3,"clear")
def race(w):
    "two local repositories publish their floors at once"
    localrepo(w,"p",3,"purge"); localrepo(w,"q",1,"purge"); w.log.clear(); pub(w,"p"); pub(w,"q"); w.run("q","status"); w.run("p","status")
    weave.held(w,"q",("setup","converge"),"push",lambda: w.run("p","setup","converge")); show_(w,"raced"); w.run("q","setup","converge"); show_(w,"q again"); w.word("q","setup","converge",answer="y"); w.mint("q")
if __name__=="__main__":
  for f in sys.argv[1:]: run(globals()[f],**(dict(clones="abc") if f=="h6" else dict(clones="",keys=("dec","not"),start=False)))
