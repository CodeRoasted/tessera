import pytest
from citations.test_foreign_history_rule import *
from support.foreign_history import *
S=Section; UNDER="stood under another storage or form"
label=replaces('"{label}. "','"{label}) "',DOCUMENT); adr,rec=spelled('prefix = "@"'),'prefix = "REC"'
L1=S(2,"[Second](a.md)",SECOND.words); L2=S(2,"[Second](b.md)","Edited words.")
SUB=S(2,"Second","Words.\n\n#### 2.1. Sub\n\nMore."); SUB2=S(2,"Deux","Others.\n\n#### 2.1. Sub\n\nMore.")
from support.view import ok
def TR(*s): return {BOOK_FILE:"# Book\n\n"+row(*s,entry="TOME-1 — Engine")+row(S(2,"Another"),entry="TOME-2 — Beside")}
def psync(world,pub):
    world.git(pub,"push","-q","origin","main"); ok(world.tessr(pub,"sync"),"sync")
    if world.git(pub,"status","--porcelain"): world.commit_all(pub,"s")
ROOTREG='''
[registries.note]
prefix = "NOTE"
title = "Root notes"
counter_start = 1

[registries.note.storage]
kind = "directory"
path = "."
file_name = "{PREFIX}-{n}-{title}.md"
candidates = "named"

[registries.note.document]
kind = "markdown"

[[registries.note.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
'''
@pytest.mark.parametrize("stranger",[False,True])
def test_m14_root(world,stranger):
    d=lambda *x: document(*x,entry="NOTE-1 — Note")
    def begin(world,pub):
        t=(pub/CONFIGURATION).read_text(); write_lf(pub/CONFIGURATION,t+ROOTREG); world.commit_all(pub,"reg"); world.git(pub,"push","-q","origin","main")
        ok(world.tessr(pub,"setup","converge"),"conv"); print(ok(world.tessr(pub,"mint","note","Note","--json"),"mint").out)
        write_lf(pub/"NOTE-1-note.md",d(SECOND,FOURTH)); world.commit_all(pub,"note"); world.git(pub,"push","-q","origin","main")
    steps=[begin,*([Step(files={"NOTE-1-note.md":d(FIRST,FOURTH)}),Step(files={"NOTE-1-note.md":d(SECOND,FOURTH)})] if stranger else []),
       Step(files={"NOTE-1-note.md":None,"NOTE-1-other.md":d(SECOND,FIFTH)}),Step(files={"NOTE-1-other.md":d(SECOND._replace(number=3),FIFTH)},lines=["relink\tNOTE-1\tNOTE-1-other.md\n",goes(SECOND,3,entry="NOTE-1")])]
    sc=followed(world,steps,"NOTE-1.2"); print(world.ledger_file(sc.pub_remote,"refs/tessera/alloc/note","entries"))
    judged(world,sc,several("First","Second",at="NOTE-1.2") if stranger else None,"NOTE-1.2","NOTE-1.3")
b,c=place("b"),place("c")
def back(stranger): return [Step(files={ENGINE_FILE:None,b:document(SECOND,FOURTH)}),*(stood(b,SECOND,FOURTH) if stranger else []),
    Step(files={b:None,c:document(SECOND,FOURTH)}),Step(files={c:document(SECOND._replace(number=3),FOURTH)},lines=[f"relink\t@-1\t{c}\n",goes(SECOND,3)])]
C={
 "m2 a title's link destination changed as its body is edited":([Step([L1]),Step([L2]),moved(L2)],None,"@-1"),
 "m5 a row's section with a deeper heading, renamed and edited with its confirm line":([Step(files=book(row(SUB),BESIDE)),Step(files=book(row(SUB2),BESIDE),lines=[confirms(SUB,"Deux","BOOK-1")]),leaves(SUB2)],None,"BOOK-1"),
 "m8 an exact move followed back, one section":(back(False),None,"@-1"),
 "m8 an exact move followed back, another section":(back(True),several("First","Second"),"@-1"),
 "m11 another form under the former prefix":([*under(label),configures(replaces(adr,rec),files={ENGINE_FILE:document(SECOND,entry=REC)}),synced,
     Step(files={ENGINE_FILE:document(SECOND._replace(number=3),entry=REC)},lines=[goes(SECOND,3,entry="REC-1")])],"REC-1 "+UNDER,"REC-1"),
 "m12 two sections and another form":([Step([FIRST]),Step([SECOND]),*under(label),moved(SECOND)],several("First","Second"),"@-1"),
 "m13 another folder, moved and edited in one commit":([configures(replaces(FOLDER,'path = "docs/decisions"\n',STORAGE),files={ENGINE_FILE:None,ELSEWHERE:document(FIRST)}),
     restores(files={ELSEWHERE:None,ENGINE_FILE:document(SECOND)}),moved(SECOND)],"@-1 "+UNDER,"@-1"),
 "m16 a row gone, then as it was in another file":([Step(files=book(BESIDE)),Step(files=book(row(SECOND),row(S(2,"Another one"),entry=NEXT))),leaves(SECOND)],None,"BOOK-1"),
 "m15 a stranger in a row headed in a former prefix":([Step(files=book(row(FIRST),BESIDE)),Step(files=MINE),configures(lambda t:t.replace('prefix = "BOOK"','prefix = "TOME"'),files=TR(SECOND)),psync,
     Step(files=TR(SECOND._replace(number=3)),lines=[goes(SECOND,3,entry="TOME-1")])],several("First","Second",at="TOME-1.2"),"TOME-1"),
 "m24 the taker stood under another section":([Step(files={ENGINE_FILE:"# @-1 — Engine\n\n## 2. Second\n\nThe second section.\n\n## 4. Top\n\nT.\n\n### 4.1. Second\n\nTaker.\n"}),Step([S(2,"Second","Taker.")]),moved(S(2,"Second","Taker."))],several("Second"),"@-1"),
}
@pytest.mark.parametrize("case",C.values(),ids=C)
def test_missing(world,case):
    steps,why,e=case
    judged(world,followed(world,steps,f"{e}.2"),why,f"{e}.2",f"{e}.3")
