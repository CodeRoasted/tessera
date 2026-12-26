from citations.test_j3_two import *
del test_two
import re
def confirm(*a,word=None):
    def f(world,pub):
        world.git(pub,"fetch","-q"); p=world.tessr(pub,*a,"--plan","--json")
        if p.code: print("  plan",a,p.code,p.err[:900]); return
        j=p.json(); w=word or j.get("project"); r=world.tessr(pub,*a,"--confirm",w,"--digest",j["digest"]); print("  $",*a,"->",r.code,(r.out+r.err).replace("\n"," / ")[:900])
    return f
def saved(world,pub): (world.root/"cfg").write_text((pub/CONFIGURATION).read_text())
def back(change=lambda s:s):
    def f(world,pub):
        (pub/".tessera").mkdir(exist_ok=True); (pub/CONFIGURATION).write_text(change((world.root/"cfg").read_text())); world.commit_all(pub,"declares again"); world.git(pub,"push","-q","origin","main")
    return f
def without(world,pub):
    s=(pub/CONFIGURATION).read_text(); i=s.index("[registries.adr]"); parts=re.split(r"(?m)^(?=\[)",s); s2="".join(p for p in parts if not re.match(r"\[+registries\.adr[\].]",p)); (pub/CONFIGURATION).write_text(s2); world.commit_all(pub,"withdraws adr"); world.git(pub,"push","-q","origin","main")
def newkey(s): return s.replace("[registries.adr","[registries.decisions").replace("[[registries.adr","[[registries.decisions").replace('"adr"','"decisions"')
def locs(world,pub):
    for k in ("adr","decisions"):
        x=world.git(world.root/"pub.git","log","--format=%h %s","refs/tessera/alloc/"+k,check=False); 
        if x: print("  ledger",k,x.replace("\n"," | ")[:300], world.ledger_file(world.root/"pub.git","refs/tessera/alloc/"+k,"entries"))
PRE=[put(A,FIRST),mv(A,B,SECOND,lines=["relink\t@-1\t"+B+"\n"]),sync,pubcheck]
END=lambda: [locs,pubcheck,probe(),out(B,SECOND),pubcheck]
R={
 "clear and set up again":([*PRE,saved,confirm("setup","clear"),commit("clear"),confirm("setup","clear",word="pub"),back(),t("init"),t("setup","converge"),t("adopt","docs/adr"),commit("a"),*END()],"@-1"),
 "key renamed by a purge":([*PRE,saved,without,t("sync"),confirm("ledger","purge","adr",word="adr"),back(newkey),t("setup","converge"),t("adopt","docs/adr"),commit("a"),*END()],"@-1"),
 "purged and declared again":([*PRE,saved,without,t("sync"),confirm("ledger","purge","adr",word="adr"),back(),t("setup","converge"),t("adopt","docs/adr"),commit("a"),*END()],"@-1"),
 "reset":([*PRE,confirm("ledger","reset","adr",word="adr"),sync,*END()],"@-1"),
 "ledger ref deleted, reset from a floor by a clone that lost it":([*PRE,g("push","-q","origin",":refs/tessera/alloc/adr"),lambda w,p:[w.git(p,"update-ref","-d",x) for x in w.git(p,"for-each-ref","--format=%(refname)","refs/tessera").split() if x.endswith("/adr")],confirm("ledger","reset","adr","--floor","20",word="adr"),t("adopt","docs/adr"),sync,*END()],"@-1"),
}
@pytest.mark.parametrize("case",R.values(),ids=R)
def test_red(world,case):
    steps,e=case
    sc=followed(world,steps,f"{e}.2")
    er=world.tessr(sc.priv,"check","--json").json()["errors"]
    r=world.tessr(sc.priv,"fix")
    print("RESULT",("WROTE" if r.code==0 else "LEFT"),"|",[x["code"] for x in er],fh.notes_of(sc).strip(),"|",r.err[:420])
