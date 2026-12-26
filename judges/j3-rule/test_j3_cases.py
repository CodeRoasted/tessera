import os, subprocess, pytest
from citations.test_foreign_history_rule import *
from support import foreign_history as fh
from support.foreign_history import *
from support.foreign_history import BOOK_FILE
from support.scopes import spelled
from support.view import ok
S=Section
def L(depth): return S(5,"See also",f"The [context]({'../'*depth}context.md).")
A,B,D,E1,E2=ENGINE_FILE,"docs/adr/b/@-1.md","docs/adr/c/d/@-1.md","docs/adr/@-1-engine.md","docs/adr/@-1-motor.md"
def put(p,*s): return Step(files={p:document(*s)})
def mv(a,b,*s,crlf=False,lines=()):
    t=document(*s); return Step(files={a:None,b:t.replace("\n","\r\n") if crlf else t},lines=lines)
def pubcheck(world,pub):
    world.git(pub,"push","-q","origin","main"); r=world.tessr(pub,"check","--tree","default"); print("  pub check:",r.code,[x for x in r.err.splitlines() if "error[" in x][:4])
def sync(world,pub):
    world.git(pub,"push","-q","origin","main"); r=world.tessr(pub,"sync"); print("  sync:",r.code,[x for x in (r.out+r.err).splitlines() if "record" in x or "error" in x])
    if world.git(pub,"status","--porcelain"): world.commit_all(pub,"what sync wrote"); world.git(pub,"push","-q","origin","main")
def t(*args,code=None):
    def f(world,pub):
        r=world.tessr(pub,*args); print("  $ tessr",*args,"->",r.code,(r.out+r.err).replace("\n"," / ")[:900])
    return f
def commit(m="c"):
    def f(world,pub): world.commit_all(pub,m) if world.git(pub,"status","--porcelain") else None; world.git(pub,"push","-q","origin","main")
    return f
def g(*a):
    def f(world,pub): print("  $ git",*a,world.git(pub,*a)[:200])
    return f
def out(p,*s,lines=()): return Step(files={p:document(S(3,s[0].title,s[0].words),*s[1:])},lines=[goes(s[0],3),*lines])
def rk(entry,*s,lines=()): return Step(files=book(row(*s,entry=entry),BESIDE),lines=lines)
C={
 "links rewritten in two moves between syncs":([put(A,SECOND,L(1)),sync,mv(A,B,SECOND,L(2)),pubcheck,put(B,FIRST,L(2)),pubcheck,put(B,SECOND,L(2)),mv(B,D,SECOND,L(3)),pubcheck,sync,out(D,SECOND,L(3)),pubcheck],"@-1"),
 "control exact":([put(A,SECOND,L(1)),sync,mv(A,B,SECOND,L(1)),put(B,FIRST,L(1)),put(B,SECOND,L(1)),mv(B,D,SECOND,L(1)),sync,out(D,SECOND,L(1))],"@-1"),
 "renamed files that link to each other, twice":([
    Step(files={A:document(SECOND,S(5,"See","[Two](@-2.md)")),"docs/adr/@-2.md":"# @-2 — Old\n"}),sync,
    Step(files={A:None,"docs/adr/@-2.md":None,E1:document(SECOND,S(5,"See","[Two](@-2-old.md)")),"docs/adr/@-2-old.md":"# @-2 — Old\n"}),pubcheck,
    put(E1,FIRST,S(5,"See","[Two](@-2-old.md)")),put(E1,SECOND,S(5,"See","[Two](@-2-old.md)")),
    Step(files={E1:None,"docs/adr/@-2-old.md":None,E2:document(SECOND,S(5,"See","[Two](@-2-older.md)")),"docs/adr/@-2-older.md":"# @-2 — Old\n"}),pubcheck,sync,
    out(E2,SECOND,S(5,"See","[Two](@-2-older.md)")),pubcheck],"@-1"),
 "line endings flipped in two moves":([mv(A,B,SECOND,crlf=True),pubcheck,put(B,FIRST),put(B,SECOND),mv(B,D,SECOND,crlf=True),pubcheck,sync,out(D,SECOND)],"@-1"),
 "relink reverted before a sync":([mv(A,B,FIRST,lines=["relink\t@-1\t"+B+"\n"]),pubcheck,g("revert","--no-edit","HEAD"),pubcheck,sync,moved(SECOND)],"@-1"),
 "relink reverted after a sync":([mv(A,B,FIRST,lines=["relink\t@-1\t"+B+"\n"]),sync,mv(B,A,SECOND,lines=["relink\t@-1\t"+A+"\n"]),pubcheck,sync,moved(SECOND)],"@-1"),
}
def newreg(world,pub):
    configured(world,pub,'\n[registries.new]\nprefix = "NEW"\ntitle = "New"\ncounter_start = 1\n[registries.new.storage]\nkind = "directory"\npath = "docs/new"\n'+NUMBERED.replace("registries.adr","registries.new"),"declares new")
def nd(*s): return document(*s,entry="NEW-1 — Engine")
N,NB="docs/new/NEW-1.md","docs/new/b/NEW-1.md"
def before(l1,l2,extra=()): return [newreg,Step(files={N:nd(FIRST,L(l1))}),commit(),t("brief","NEW-1.2"),pubcheck,*extra,Step(files={N:nd(SECOND,L(l1))}),Step(files={N:None,NB:nd(SECOND,L(l2))}),commit(),t("setup","converge"),t("adopt","docs/new"),commit(),pubcheck,
   Step(files={NB:nd(SECOND._replace(number=3),L(l2))},lines=[goes(SECOND,3,entry="NEW-1")])]
C["moved with its links before the ledger starts"]=(before(1,2),"NEW-1")
C["control: moved exactly before the ledger starts"]=(before(1,1),"NEW-1")
C["relinked twice between syncs, as next says"]=([mv(A,B,FIRST),t("relink","ADR-1",spelled(B)),commit(),pubcheck,mv(B,D,SECOND),t("relink","ADR-1",spelled(D)),pubcheck],"@-1")
@pytest.mark.parametrize("case",C.values(),ids=C)
def test_case(world,case):
    steps,e=case
    sc=followed(world,steps,f"{e}.2")
    er=world.tessr(sc.priv,"check","--json").json()["errors"]
    r=world.tessr(sc.priv,"fix")
    print("RESULT",("WROTE" if r.code==0 else "LEFT"),"|",[x["code"] for x in er],fh.notes_of(sc).strip(),"|",r.err[:420])
