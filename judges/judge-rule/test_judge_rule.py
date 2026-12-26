"""Judge's cases: expected outcome from ADR-33.2.6.1's text."""
import os, pytest
from citations.test_foreign_history_rule import (judged, several, EDITED, DEUX, OTHER, ANEW, LOWER, FOURTH, FIFTH, GONE, TWICE,
    under, relinks, place, ELSEWHERE, FOLDER, STORAGE, ROWS, DOCUMENT, leaves, MINE, RENAMED, MOTOR, BOOK_STORAGE)
from support import foreign_history as fh
from support.foreign_history import *
from support.foreign_history import BOOK_FILE, _begun
from support.scopes import spelled
from support.view import ok
S = Section
UNDER = "@-1 stood under another storage or form"
T1 = spelled("@-1.2.1"); 

def raw(text):  return Step(files={ENGINE_FILE: text})
def nested(n, title, body, kid=None, entry="@-1 — Engine", extra=""):
    t = f"# {entry}\n\n## {n}. {title}\n\n{body}\n"
    if kid: t += f"\n### {n}.1. {kid[0]}\n\n{kid[1]}\n"
    return t + extra
def h(b): import hashlib; d=b.encode(); return hashlib.sha1(b"blob %d\0"%len(d)+d).hexdigest()
def line(a, t, b, to, t2=None): return f"section\t{a}\t{t}\t{to}\t{t if t2 is None else t2}\t{h(b)}\n"

def octopus(world, pub):
    g=lambda *a: world.git(pub,*a)
    base=g("rev-parse","HEAD")
    for name,secs in (("a",[SECOND,S(5,"A")]),("b",[SECOND,S(6,"B")]),("c",[FIRST])):
        g("switch","-q","-c",name,base); land(world,pub,Step(secs),name)
        if name=="c": land(world,pub,Step([SECOND]),"c2")
    g("switch","-q","main"); land(world,pub,Step([SECOND,FOURTH]),"m")
    tree=g("rev-parse","HEAD^{tree}")
    c=g("commit-tree",tree,"-p","HEAD","-p","a","-p","b","-p","c","-m","octo"); g("reset","-q","--hard",c)
def octoclean(world, pub):
    g=lambda *a: world.git(pub,*a)
    base=g("rev-parse","HEAD")
    for name,secs in (("a",[SECOND,S(5,"A")]),("b",[EDITED,S(6,"B")]),("c",[DEUX])):
        g("switch","-q","-c",name,base); land(world,pub,Step(secs),name)
    g("switch","-q","main"); land(world,pub,Step([SECOND,FOURTH]),"m")
    tree=g("rev-parse","HEAD^{tree}")
    c=g("commit-tree",tree,"-p","HEAD","-p","a","-p","b","-p","c","-m","octo"); g("reset","-q","--hard",c)
def unrelated(stranger, with_config=True):
    def act(world,pub):
        g=lambda *a: world.git(pub,*a)
        g("switch","-q","--orphan","root2")
        g("checkout","main","--",CONFIGURATION) if with_config else None
        land(world,pub,Step([FIRST] if stranger else [SECOND]),"root2")
        if stranger: pass
        r=g("rev-parse","HEAD"); g("switch","-q","main")
        c=g("commit-tree",g("rev-parse","HEAD^{tree}"),"-p","HEAD","-p",r,"-m","graft"); g("reset","-q","--hard",c)
    return act
def evil(held, mode=None):
    return merges([Step([EDITED])],[Step([SECOND,FOURTH])],Step(held))
def execmode(world,pub):
    world.git(pub,"update-index","--chmod=+x",spelled(ENGINE_FILE)); world.git(pub,"commit","-q","-m","x"); world.git(pub,"checkout","-q","--",".")

CASES={
 # hole 3: the taker's Address is given twice in the parent version
 "hole: taker stood at .3, a number given twice, same title": ([Step([SECOND, ANEW._replace(number=3), S(3,"Other")]), Step([ANEW]), moved(ANEW,to=4)], several("Second"),"@-1.4"),
 "hole: same, over its body": ([Step([SECOND, LOWER._replace(number=3), S(3,"Other")]), Step([LOWER]), moved(LOWER,to=4)], several("Second","a second title"),"@-1.4"),
 "octopus, stranger in the 4th parent": ([octopus, moved(SECOND,beside=[FOURTH])], several("First","Second")),
 "octopus, all one": ([octoclean, moved(SECOND,beside=[FOURTH])], None),
 "unrelated root with a stranger": ([unrelated(True), moved(SECOND)], several("First","Second")),
 "unrelated root with a stranger, no configuration": ([unrelated(True,False), moved(SECOND)], None),
 "unrelated root, the same bytes": ([unrelated(False), moved(SECOND)], None),
 "evil merge, a stranger only in the merge": ([evil([FIRST]), Step([SECOND]), moved(SECOND)], several("First","Second")),
 "evil merge, title of one and body of the other": ([evil([EDITED,FIFTH]), moved(EDITED,beside=[FIFTH])], None),
 "deleted and restored edited": ([Step(files={ENGINE_FILE:None}), Step([EDITED]), moved(EDITED)], several("Second")),
 "deleted and restored as it was": ([Step(files={ENGINE_FILE:None}), Step([SECOND]), moved(SECOND)], None),
 "mode changed": ([execmode, moved(SECOND)], None),
 "a stranger only on a commit then reverted": ([Step([FIRST]), Step([SECOND]), moved(SECOND)], several("First","Second")),
 "a copy at an unrelated path": ([Step(files={"docs/copy.md":document(FIRST)}), moved(SECOND)], None),
 "setext/closed heading, title the same": ([raw("# @-1 — Engine\n\n2. Second\n---\n\nThe second section.\n"), Step([SECOND]), moved(SECOND)], None),
 "stranger in a CRLF version": ([raw(document(FIRST).replace("\n","\r\n")), Step([SECOND]), moved(SECOND)], several("First","Second")),
 "stranger hidden in a code block is none": ([raw(document(SECOND)+"\n```\n## 2. First\n```\n"), Step([SECOND]), moved(SECOND)], None),
 "stranger under a deeper heading": ([raw("# @-1 — Engine\n\n### 2. First\n\nx\n"), Step([SECOND]), moved(SECOND)], several("First","Second")),
 "folder changed and changed back while the document did not stand": ([Step(files={ENGINE_FILE:None}), *under(replaces(FOLDER,'path = "docs/decisions"\n',STORAGE)), Step([SECOND]), moved(SECOND)], None),
 "stranger in the other folder, tip form the same": ([configures(replaces(FOLDER,'path = "docs/decisions"\n',STORAGE), files={ENGINE_FILE:None,ELSEWHERE:document(FIRST)}), restores(files={ELSEWHERE:None,ENGINE_FILE:document(SECOND)}), moved(SECOND)], several("First","Second")+"|"+UNDER),
 "two paths at once, stranger at the recorded one": ([relinks(ENGINE_FILE,place("b"),SECOND,FOURTH), synced, Step(files={place("b"):document(SECOND._replace(number=3),FOURTH)},lines=[goes(SECOND,3)])], None),
}
@pytest.mark.parametrize("case", CASES.values(), ids=CASES)
def test_case(world, case):
    steps, why, offered = (*case,"@-1.3")[:3]
    judged(world, followed(world, steps), why, offered=offered)

A,B="# @-1 — Engine\n\n## 2. Second\n\nThe second section.\n", None
def deep(n,p,pb,k,kb): return f"# @-1 — Engine\n\n## {n}. {p}\n\n{pb}\n\n### {n}.1. {k}\n\n{kb}\n"
def body(b): return f"\n{b}\n"
NEST={
 "nested moved with its parent": ([raw(deep(2,"Second","P.","Kid","K.")), Step(files={ENGINE_FILE:deep(3,"Second","P.","Kid","K.")},
     lines=[line("@-1.2.1","Kid",body("K."),"@-1.3.1")])], None),
 "nested, a stranger before": ([raw(deep(2,"Second","P.","Alien","A.")), raw(deep(2,"Second","P.","Kid","K.")), Step(files={ENGINE_FILE:deep(3,"Second","P.","Kid","K.")},
     lines=[line("@-1.2.1","Kid",body("K."),"@-1.3.1")])], several("Alien","Kid",at="@-1.2.1")),
 "nested, its parent replaced by another whose child has the same title and body": ([raw(deep(2,"Second","P.","Kid","K.")), raw(deep(2,"Other","Q.","Kid","K.")), Step(files={ENGINE_FILE:deep(3,"Other","Q.","Kid","K.")},
     lines=[line("@-1.2.1","Kid",body("K."),"@-1.3.1")])], None),
 "only the parent has a line": ([raw(deep(2,"Second","P.","Kid","K.")), Step(files={ENGINE_FILE:deep(3,"Second","P.","Kid","K.")},
     lines=[line("@-1.2","Second",body("P.\n\n### 2.1. Kid\n\nK."),"@-1.3")])], "NOOFFER"),
}
@pytest.mark.parametrize("case", NEST.values(), ids=NEST)
def test_nested(world, case):
    steps, why = case
    sc=followed(world, steps, "@-1.2.1")
    if why=="NOOFFER":
        e=world.tessr(sc.priv,"check","--json").json()["errors"]; assert [x["code"] for x in e]==["E-CITE-SECTION"], e; return
    judged(world, sc, why, "@-1.2.1","@-1.3.1")

# File registry whose prefix changed
def tome(text): return text.replace('prefix = "BOOK"','prefix = "TOME"')
TR=lambda *s: {BOOK_FILE:"# Book\n\n"+row(*s,entry="TOME-1 — Engine")+row(S(2,"Another"),entry="TOME-2 — Beside")}
@pytest.mark.parametrize("sync",[True])
@pytest.mark.parametrize("stranger",[False,True])
def test_file_registry_former_prefix(world, stranger, sync):
    steps=[*([Step(files=book(row(FIRST),BESIDE)),Step(files=MINE)] if stranger else []), configures(tome, files=TR(SECOND)), synced,
           Step(files=TR(SECOND._replace(number=3)), lines=[goes(SECOND,3,entry="TOME-1")])]
    sc=followed(world, steps, "TOME-1.2")
    print(world.ledger_file(sc.pub_remote,"refs/tessera/alloc/book","entries"))
    judged(world, sc, several("First","Second",at="TOME-1.2") if stranger else None,"TOME-1.2","TOME-1.3")

# Row relinked, then the relink line gone after sync, stranger under the middle key
def keyed(k,*s): return Step(files=book(row(*s,entry=k),BESIDE))
@pytest.mark.parametrize("stranger",[False,True])
def test_row_key_chain(world,stranger):
    r=lambda k,key,*s: Step(files=book(row(*s,entry=k),BESIDE),lines=[f"relink\tBOOK-1\t{BOOK_FILE}#{key}\n"])
    steps=[r("Motor","motor",SECOND),synced,*([keyed("Motor",FIRST),keyed("Motor",SECOND)] if stranger else []),
           r("Turbine","turbine",SECOND),synced, Step(files=book(row(SECOND._replace(number=3),entry="Turbine"),BESIDE),lines=[goes(SECOND,3,entry="BOOK-1")])]
    sc=followed(world,steps,"BOOK-1.2")
    print((sc.pub/MOVES).read_text())
    judged(world,sc,several("First","Second",at="BOOK-1.2") if stranger else None,"BOOK-1.2","BOOK-1.3")

# reading 4: the File registry had another form before the row existed
def test_row_other_form_before_the_row(world):
    """BOOK-3 is minted after `level` was changed and changed back."""
    def mint(world,pub):
        world.git(pub,"push","-q","origin","main")
        assert ok(world.tessr(pub,"mint","book","Third","--json"),"mint").json()["id"]=="BOOK-3"
        t=(pub/BOOK_FILE).read_text(); i=t.index("## BOOK-3"); 
        write_lf(pub/BOOK_FILE, t[:i]+row(SECOND,entry="BOOK-3 — Third")); world.commit_all(pub,"third")
    def mv(world,pub):
        t=(pub/BOOK_FILE).read_text(); i=t.index("## BOOK-3")
        land(world,pub,Step(files={BOOK_FILE:t[:i]+row(SECOND._replace(number=3),entry="BOOK-3 — Third")},lines=[goes(SECOND,3,entry="BOOK-3")]),"mv")
    sc=followed(world,[*under(replaces("level = 2","level = 3",ROWS)),mint,mv],"BOOK-3.2")
    judged(world,sc,None,"BOOK-3.2","BOOK-3.3")
