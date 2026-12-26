from citations.test_j3_cases import *
del test_case
from citations.test_j3_cases import C as _C
def probe(addr="@-1.2"):
    def f(world,pub):
        world.git(pub,"push","-q","origin","main"); priv=world.root/"priv-clone"; world.tessr(priv,"system","fetch")
        r=world.tessr(priv,"check","--json"); j=r.json(); 
        print("  PROBE priv:",r.code,[x["code"] for x in j["errors"]], {k:[(c.get("verdict")) for c in v["citations"]] for k,v in (j.get("scopes") or {}).items()})
        b=world.tessr(priv,"brief",spelled("pub::"+addr)); print("     brief:",b.code,[l for l in (b.out+b.err).splitlines() if "node:" in l or "error" in l][:2])
    return f
def dropline(world,pub):
    p=pub/MOVES; p.write_text("".join(l for l in p.read_text().splitlines(True) if not l.startswith("relink"))); print("  deleted the relink line by hand, as next says")
def T(*a): return ok
LK=lambda d: L(d)
def clear(world,pub):
    r=world.tessr(pub,"setup","clear","--plan","--json"); print("  clear plan",r.code,(r.out+r.err)[:1500].replace("\n"," / "))
D2={
 "1 revert of a rename with an edit, its relink line landed":([mv(A,B,FIRST),t("relink","ADR-1",spelled(B)),commit(),pubcheck,probe(),g("revert","--no-edit","HEAD~1..HEAD"),pubcheck,probe(),moved(SECOND),pubcheck],"@-1"),
 "2 renamed and edited twice, the line edited as next says":([mv(A,B,FIRST),t("relink","ADR-1",spelled(B)),commit(),pubcheck,probe(),mv(B,A,SECOND),pubcheck,dropline,commit(),pubcheck,sync,moved(SECOND),pubcheck],"@-1"),
 "3 same, on to a third path":([mv(A,B,FIRST),t("relink","ADR-1",spelled(B)),commit(),pubcheck,probe(),mv(B,D,SECOND),t("relink","ADR-1",spelled(D)),dropline,t("relink","ADR-1",spelled(D)),commit(),pubcheck,sync,out(D,SECOND),pubcheck],"@-1"),
 "4 moved with its links, edited, both reverted":([put(A,SECOND,L(1)),Step(files={"docs/context.md":"# C\n","docs/adr/context.md":None} if 0 else {"docs/context.md":"# C\n"}),sync,mv(A,B,SECOND,L(2)),pubcheck,probe(),put(B,FIRST,L(2)),pubcheck,probe(),g("revert","--no-edit","HEAD"),g("revert","--no-edit","HEAD~2"),pubcheck,probe(),out(A,SECOND,L(1)),pubcheck],"@-1"),
 "5 moved with CRLF, edited, both reverted":([mv(A,B,SECOND,crlf=True),pubcheck,probe(),put(B,FIRST),pubcheck,probe(),g("revert","--no-edit","HEAD"),g("revert","--no-edit","HEAD~2"),pubcheck,moved(SECOND)],"@-1"),
 "6 control: moved alone, edited, both reverted":([mv(A,B,SECOND),pubcheck,probe(),put(B,FIRST),pubcheck,probe(),g("revert","--no-edit","HEAD"),g("revert","--no-edit","HEAD~2"),pubcheck,moved(SECOND)],"@-1"),
 "7 a merge of a rename with an edit, reverted by its merge":([merges([],[mv(A,B,FIRST,lines=["relink\t@-1\t"+B+"\n"])],Step(files={A:None,B:document(FIRST)},lines=["relink\t@-1\t"+B+"\n"])),pubcheck,probe(),g("revert","--no-edit","-m","1","HEAD"),pubcheck,moved(SECOND),pubcheck],"@-1"),
}
def docs0(*s): return Step(files={N:nd(*s)})
def two(l1,l2): return [docs0(FIRST,L(l1)),newreg,commit(),t("brief","NEW-1.2"),pubcheck,probe("NEW-1.2"),docs0(SECOND,L(l1)),Step(files={N:None,NB:nd(SECOND,L(l2))}),commit(),t("setup","converge"),t("adopt","docs/new"),commit(),pubcheck,probe("NEW-1.2"),
   Step(files={NB:nd(SECOND._replace(number=3),L(l2))},lines=[goes(SECOND,3,entry="NEW-1")])]
D2["8 documents before the declaration, moved with links before the ledger starts"]=(two(1,2),"NEW-1")
D2["9 control, exact"]=(two(1,1),"NEW-1")
def rowre(h,*s): return Step(files=book(row(*s,entry=h),BESIDE))
D2["10 a row headed and edited anew, relinked, reverted"]=([rowre("Turbine",FIRST),t("relink","BOOK-1",BOOK_FILE+"#turbine"),commit(),pubcheck,probe("BOOK-1.2"),g("revert","--no-edit","HEAD~1..HEAD"),pubcheck,leaves(SECOND),pubcheck],"BOOK-1")
D2["11 clear"]=([mv(A,B,FIRST),t("relink","ADR-1",spelled(B)),commit(),sync,put(B,SECOND),clear],"@-1")
@pytest.mark.parametrize("case",D2.values(),ids=D2)
def test_two(world,case):
    steps,e=case
    sc=followed(world,steps,f"{e}.2")
    er=world.tessr(sc.priv,"check","--json").json()["errors"]
    r=world.tessr(sc.priv,"fix")
    print("RESULT",("WROTE" if r.code==0 else "LEFT"),"|",[x["code"] for x in er],fh.notes_of(sc).strip(),"|",r.err[:420])
