from citations.test_j2_cases import *
def told(world,pub):
    """HTTP declared while BOOK-1's row is headed `HTTP-2 support`: what `tessr check` says of the row."""
    configured(world,pub,HTTP+OTHERREG,"pub: http"); r=world.tessr(pub,"setup","converge"); print("RESULT converge",r.code,r.err[:200])
    print("RESULT check in pub:",world.tessr(pub,"check").err[:330])
W="Support of requests"
def tome(*s): return "# Book\n\n"+row(*s,entry="TOME-1 — Engine")+row(S(2,"Another"),entry="TOME-2 — Beside")
M={
 "told to reword the heading":([
    relrow("HTTP-2 support","http-2-support",FIRST), synced, Step(files=book(row(SECOND,entry="HTTP-2 support"),BESIDE)),
    told, relrow(W,"support-of-requests",SECOND), synced,
    Step(files=book(row(SECOND._replace(number=3),entry=W),BESIDE),lines=[goes(SECOND,3,entry="BOOK-1")])],BK("First","Second"),"BOOK-1"),
 "control: no HTTP registry":([
    relrow("HTTP-2 support","http-2-support",FIRST), synced, Step(files=book(row(SECOND,entry="HTTP-2 support"),BESIDE)),
    relrow(W,"support-of-requests",SECOND), synced,
    Step(files=book(row(SECOND._replace(number=3),entry=W),BESIDE),lines=[goes(SECOND,3,entry="BOOK-1")])],BK("First","Second"),"BOOK-1"),
 "a text key that reads as an id under the prefix the tip declares":([
    relrow("TOME-7 — support","tome-7-support",SECOND), synced,
    Step(files=book(row(FIRST,entry="TOME-7 — support"),BESIDE)),Step(files=book(row(SECOND,entry="TOME-7 — support"),BESIDE)),
    relrow("BOOK-1 — Engine","BOOK-1",SECOND),synced,
    configures(replaces('prefix = "BOOK"','prefix = "TOME"'),files={BOOK_FILE:tome(SECOND)}),synced,
    Step(files={BOOK_FILE:tome(SECOND._replace(number=3))},lines=[goes(SECOND,3,entry="TOME-1")])],several("First","Second",at="TOME-1.2"),"TOME-1"),
}
@pytest.mark.parametrize("case",M.values(),ids=M)
def test_case(world,case):
    steps,why,e=case
    sc=followed(world,steps,f"{e}.2")
    er=world.tessr(sc.priv,"check","--json").json()["errors"]
    r=world.tessr(sc.priv,"fix")
    print("RESULT",("WROTE" if r.code==0 else "LEFT"),"| expected:",why,"|",[x["code"] for x in er],fh.notes_of(sc).strip(),"|",r.err[:300])
