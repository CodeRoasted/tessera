from citations.test_j2_third import *
SB=row(SECOND)+BESIDE
def bk(entry,*s,lines=()): return Step(files={BOOK_FILE:"# Book\n\n"+row(SECOND)+BESIDE+row(*s,entry=entry)},lines=lines)
def adopt(world,pub):
    world.git(pub,"push","-q","origin","main"); r=world.tessr(pub,"adopt",BOOK_FILE); print("RESULT adopt",r.code,r.out[:200],r.err[:300])
    if world.git(pub,"status","--porcelain"): world.commit_all(pub,"adopted"); world.git(pub,"push","-q","origin","main")
    print("RESULT ledger",world.ledger_file(world.root/"pub.git","refs/tessera/alloc/book","entries"))
H="HTTP-2 support"; W="Support of requests"
N={"a row born under a heading that a later prefix reads":([bk(H,FIRST),adopt,bk(H,SECOND),told,bk(W,SECOND,lines=[f"relink\tBOOK-3\t{BOOK_FILE}#support-of-requests\n"]),synced,
   bk(W,SECOND._replace(number=3),lines=[goes(SECOND,3,entry="BOOK-3")])],"several","BOOK-3"),
 "control, no such prefix":([bk(H,FIRST),adopt,bk(H,SECOND),bk(W,SECOND,lines=[f"relink\tBOOK-3\t{BOOK_FILE}#support-of-requests\n"]),synced,
   bk(W,SECOND._replace(number=3),lines=[goes(SECOND,3,entry="BOOK-3")])],"several","BOOK-3")}
@pytest.mark.parametrize("case",N.values(),ids=N)
def test_n(world,case):
    steps,why,e=case
    sc=followed(world,steps,f"{e}.2")
    er=world.tessr(sc.priv,"check","--json").json()["errors"]
    r=world.tessr(sc.priv,"fix")
    print("RESULT",("WROTE" if r.code==0 else "LEFT"),"| expected:",why,"|",[x["code"] for x in er],fh.notes_of(sc).strip(),"|",r.err[:400])
