from citations.test_j3_red import *
del test_red
def horizon(world,pub):
    world.git(pub,"fetch","-q"); h=world.git(pub,"rev-parse","HEAD").strip(); print("  $ setup horizon")
    r=world.tessr(pub,"setup","horizon",h); print("   ",r.code,(r.out+r.err)[:500]); commit("horizon")(world,pub)
R2={
 "clear and set up again":([*PRE,saved,confirm("setup","clear"),commit("clear"),confirm("setup","clear"),back(),t("setup","converge"),t("adopt","docs/adr"),commit("a"),*END()],"@-1"),
 "same, no retired file":([*PRE,Step(files={"docs/adr/@-2.md":None}) if 0 else (lambda w,p:None),saved,confirm("setup","clear"),commit("clear"),confirm("setup","clear"),back(),t("init"),commit("a"),*END()],"@-1"),
 "purged, the horizon moved, declared again":([*PRE,saved,without,confirm("ledger","purge","adr",word="adr"),horizon,lambda w,p:(w.root/"cfg").write_text((p/CONFIGURATION).read_text()+(lambda c:"\n".join(x for x in __import__("re").split(r"(?m)^(?=\[)",c) if __import__("re").match(r"\[+registries\.adr[\].]",x)))((w.root/"cfg").read_text())),back(),t("setup","converge"),t("adopt","docs/adr"),commit("a"),*END()],"@-1"),
 "key renamed by a purge and the horizon moved":([*PRE,saved,without,confirm("ledger","purge","adr",word="adr"),horizon,lambda w,p:(w.root/"cfg").write_text((p/CONFIGURATION).read_text()+(lambda c:"\n".join(x for x in __import__("re").split(r"(?m)^(?=\[)",c) if __import__("re").match(r"\[+registries\.adr[\].]",x)))((w.root/"cfg").read_text())),back(newkey),t("setup","converge"),t("adopt","docs/adr"),commit("a"),*END()],"@-1"),
}
@pytest.mark.parametrize("case",R2.values(),ids=R2)
def test_redd(world,case):
    steps,e=case
    sc=followed(world,steps,f"{e}.2")
    er=world.tessr(sc.priv,"check","--json").json()["errors"]
    r=world.tessr(sc.priv,"fix")
    print("RESULT",("WROTE" if r.code==0 else "LEFT"),"|",[x["code"] for x in er],fh.notes_of(sc).strip(),"|",r.err[:420])
