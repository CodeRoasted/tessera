"""C6 at an unchanged path that an Entry comes to resolve to."""
from hand1 import *
def case(f):
    if __name__!='__main__' or only and f.__name__ not in only: return
    print("####",f.__name__)
    try: f()
    except Exception as e: import traceback; print("!!",f.__name__); traceback.print_exc(limit=3)
FILE='''[registries.rules]
prefix = "RUL"
title = "R"
counter_start = 1
[registries.rules.storage]
kind = "file"
path = "docs/rules.md"
[registries.rules.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
'''
DIR='''[registries.rules]
prefix = "RUL"
title = "R"
counter_start = 1
[registries.rules.storage]
kind = "directory"
path = "docs/rules"
file_name = "{n}-{title}.md"
'''
SH='[registries.rules.shape]\nmax_lines = 2\n'
@case
def other_kind():
    r=Repo("ok",{".tessera/registries.toml":conf(extra=FILE,glob=False),"docs/rules.md":"# R\n\n## RUL-1 — One\n\nx\n","docs/adr/REC-1.md":"# a\n","README.md":"x"})
    r.write({".tessera/registries.toml":conf(extra=DIR,glob=False),"docs/rules.md":None,"docs/rules/1-one.md":"# One\n\nx\n","docs/rules/1-two.md":"# Two\n\ny\n"}); r.commit("kind")
    r.write({".tessera/registries.toml":conf(extra=DIR+SH,glob=False)}); r.commit("shape"); show(r,"two files state 1")
    r.stage({"docs/rules/1-two.md":None}); show(r,"one of the two removed: the other, unchanged, resolves"); r.close()
@case
def staged_stated():
    """an unregistered candidate that states an unbound Entry's number: its words change once the Entry is back"""
    r=Repo("ss",{".tessera/registries.toml":conf(glob=False),"docs/adr/old.md":"# Old\n\ntext\n","README.md":"x"})
    print(r.tessr("adopt","docs/adr/old.md").stdout); r.commit("adopted")
    r.write({"docs/adr/old.md":None,"docs/adr/REC-1.md":"# Another text\n\nentirely\n"}); r.commit("gone"); 
    r.stage({"docs/adr/old.md":"# Old\n\ntext\n"}); show(r,"the Entry's file put back"); r.close()
@case
def renamed_count():
    r=Repo("rc",{".tessera/registries.toml":conf(glob=False).replace('title = "D"','title = "D"\nlifetime = "temporary"')+'[registries.adr.shape]\nmax_entries = 1\n',"docs/adr/REC-1.md":"# a\n","docs/adr/REC-2.md":"# b\n","docs/adr/REC-3.md":"# c\n","README.md":"x"})
    show(r,"HEAD"); r.git("mv","docs/adr/REC-1.md","docs/adr/z.md"); show(r,"the first renamed, no count changed"); r.close()
def moves_case(name, line, stage, extra={}, pre=None):
    r=Repo(name,{".tessera/registries.toml":conf(glob=False),"docs/adr/REC-1.md":"# a\n\none\n","docs/adr/REC-2.md":"# b\n\ntwo\n","README.md":"x",**extra})
    r.write({".tessera/moves":line}); r.commit("an old line"); 
    if pre: pre(r); r.commit("pre")
    stage(r); r.git("add","-A"); show(r,name); r.close()
@case
def moves_words():
    moves_case("relink line, REC-1 bound; REC-1.md moved whole","relink\tREC-1\tdocs/adr/REC-2.md\n",lambda r:r.git("mv","docs/adr/REC-1.md","docs/adr/uno.md"))
    moves_case("relink line to a file absent; the target removed","relink\tREC-1\tdocs/adr/REC-2.md\n",lambda r:r.write({"docs/adr/REC-2.md":None}))
    moves_case("relink line to an absent file; that file added","relink\tREC-1\tdocs/adr/three.md\n",lambda r:r.write({"docs/adr/three.md":"# x\n"}))
    moves_case("section line whose target goes","section\tREC-1.1\tA\tREC-2.1\tB\t"+"0"*40+"\n",lambda r:r.write({"docs/adr/REC-2.md":"# b\n\n## 1. C\n\nx\n"}))
    moves_case("adopt line","adopt\tdocs/adr/new.md\n",lambda r:r.write({"docs/adr/new.md":"# x\n"}))
@case
def target_moves():
    def base(name): 
        r=Repo(name,{".tessera/registries.toml":conf(glob=False),"docs/adr/REC-1.md":rec(1,("Notes","A.")),"a.md":"See REC-1.1.\n","docs/adr/REC-2.md":rec(2,("X","y"))})
        r.write({"docs/adr/REC-1.md":rec(1,("N1","b"),("Notes","A."))}); r.commit("moved to .2"); return r
    r=base("tm"); r.stage({"docs/adr/REC-1.md":rec(1,("N1","b"),("N2","c"),("Notes","A."))}); show(r,"another section put before it: the old finding's target is now .3"); 
    r.stage({"docs/adr/REC-1.md":rec(1,("N2","c"),("N1","b"),("Notes","A."))}); show(r,"... put first, so REC-1.1 changes too"); r.close()
@case
def place():
    sh='[registries.adr.shape]\ncited_from = ["rules"]\n'
    c=conf(extra=FILE,glob=False,shape=sh); d=conf(extra=DIR,glob=False,shape=sh)
    r=Repo("pl",{".tessera/registries.toml":c,"docs/rules.md":"# R\n\n## RUL-1 — One\n\nx\n","docs/adr/REC-1.md":"# a\n","README.md":"x"})
    r.write({".tessera/registries.toml":d,"docs/rules.md":None,"docs/rules/1-one.md":"# One\n\nSee REC-1.\n","docs/rules/1-two.md":"# Two\n\ny\n"}); r.commit("kind"); show(r,"two files state 1")
    r.write({".tessera/ignore.toml":ig(("E-CITE-FROM","docs/rules/1-one.md","REC-1",1))}); r.commit("item")
    r.stage({"docs/rules/1-two.md":None}); show(r,"the other removed: 1-one.md, unchanged, is an Entry's file, which may cite REC-1"); r.close()
@case
def base_stops():
    """HEAD stops at C1 (a Ledger its initialisation does not decide); a commit that touches no file under .tessera/ ends that"""
    P='[registries.plans]\nprefix = "PLAN"\ntitle = "P"\ncounter_start = 1\n[registries.plans.storage]\nkind = "directory"\npath = "docs/plans"\n'
    r=Repo("bs",{".tessera/registries.toml":conf(glob=False),"docs/adr/REC-1.md":"# a\n","README.md":"See REC-9.\n","docs/plans/p.md":"# P\n"})
    r.write({".tessera/registries.toml":conf(glob=False,extra=P)}); r.commit("declared, never converged")
    r.stage({"docs/plans/p.md":None}); show(r,"the undecided candidate removed"); r.close()
@case
def crash_remote():
    P='[registries.plans]\nprefix = "PLAN"\ntitle = "P"\ncounter_start = 1\n[registries.plans.storage]\nkind = "directory"\npath = "docs/plans"\n'
    r=Repo("cr",{".tessera/registries.toml":conf(glob=False,remote="origin"),"docs/adr/REC-1.md":"# a\n","README.md":"x\n"},remote=True)
    r.write({".tessera/registries.toml":conf(glob=False,remote="origin",extra=P)}); r.commit("declared, never converged"); r.git("push","-q","origin","main")
    r.write({"README.md":"See PLAN-2.\n"}); r.git("add","-A"); q=r.tessr("check","--tree","staged"); print(q.returncode,(q.stdout+q.stderr)[:700]); q=r.tessr("system","pre-commit"); print("hook",q.returncode,(q.stdout+q.stderr)[:500]); r.close()
@case
def crash2():
    P='[registries.plans]\nprefix = "PLAN"\ntitle = "P"\ncounter_start = 1\n[registries.plans.storage]\nkind = "directory"\npath = "docs/plans"\n'
    for k in ("", 'debt = ["a.md"]\n', 'history = ["a.md"]\n', 'exclude = ["a.md"]\n', "item"):
        d="" if k=="item" else k
        for land in (True, False):
            r=Repo("c2",{".tessera/registries.toml":conf(glob=False,remote="origin",debt=d),"docs/adr/REC-1.md":"# a\n","docs/plans/p.md":"# PLAN-1 — P\n","docs/plans/PLAN-1.md":"# PLAN-1 — P\n"[:0] or "# P\n","a.md":"x\n"},remote=True)
            r.write({"docs/plans/p.md":None,"a.md":"See PLAN-2.\n",".tessera/registries.toml":conf(glob=False,remote="origin",extra=P,debt=d)}); 
            if k=="item": r.write({".tessera/ignore.toml":ig(("E-CITE-UNKNOWN","a.md","PLAN-2",1))})
            r.commit("declared"); 
            if land: r.git("push","-q","origin","main")
            q=r.tessr("check","--tree","staged"); o=q.stdout+q.stderr; print(repr(k),"landed" if land else "not landed",q.returncode,[l[:170] for l in o.splitlines() if "error[" in l or "internal" in l.lower() or "RuntimeError" in l]); r.close()
