import os, pytest, shutil
from citations.test_j2_cases import *
def back_over_link(world,pub):
    old=pub/spelled(ENGINE_FILE); new=pub/spelled(b); old.unlink(); os.rename(new,old); world.commit_all(pub,"moved back over the link")
def lbl(world,pub):
    t=(pub/CONFIGURATION).read_text()
M={
 "left a link, stranger, moved back over the link":([symlink_left,*stranger(b),back_over_link,moved(SECOND)],SM,"@-1"),
 "control: left nothing, stranger, moved back":([Step(files={ENGINE_FILE:None,b:document(SECOND)}),*stranger(b),Step(files={b:None,ENGINE_FILE:document(SECOND)}),moved(SECOND)],SM,"@-1"),
 # the prefix became a prefix of this registry
 "a row headed in what is a former prefix now":([
    relrow("TOME-7 support","tome-7-support",SECOND), synced,
    Step(files=book(row(FIRST,entry="TOME-7 support"),BESIDE)),Step(files=book(row(SECOND,entry="TOME-7 support"),BESIDE)),
    relrow("BOOK-1 — Engine","BOOK-1",SECOND),synced,
    configures(replaces('prefix = "BOOK"','prefix = "TOME"'),files={BOOK_FILE:"# Book\n\n"+row(SECOND,entry="TOME-1 — Engine")+row(S(2,"Another"),entry="TOME-2 — Beside")}),synced,
    Step(files={BOOK_FILE:"# Book\n\n"+row(SECOND._replace(number=3),entry="TOME-1 — Engine")+row(S(2,"Another"),entry="TOME-2 — Beside")},lines=[goes(SECOND,3,entry="TOME-1")])],several("First","Second",at="TOME-1.2"),"TOME-1"),
 "key twice, the other copy the taker's, one title to two bodies":([
    Step(files=book(row(SECOND),row(LOWER._replace(number=3)),BESIDE)), Step(files=book(row(LOWER),BESIDE)), leaves(LOWER)],BK("Second","a second title"),"BOOK-1"),
}
@pytest.mark.parametrize("case",M.values(),ids=M)
def test_case(world,case):
    steps,why,e=case
    sc=followed(world,steps,f"{e}.2")
    er=world.tessr(sc.priv,"check","--json").json()["errors"]
    r=world.tessr(sc.priv,"fix")
    print("RESULT",("WROTE" if r.code==0 else "LEFT"),"| expected:",why,"|",[x["code"] for x in er],fh.notes_of(sc).strip(),"|",r.out[:60],r.err[:420])
