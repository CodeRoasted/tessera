import sys; sys.path.insert(0,"/home/user/lab/verdict6"); sys.argv=["x","none"]; sys.dont_write_bytecode=True
import lib, json; lib.T="/home/user/lab/trials/hook-design"
from hand1 import *
def chk(r,w):
    for a in ([],["--changed"]):
        o=r.tessr("check","--tree","staged","--json",*a); j=json.loads(o.stdout)
        print(w,a,o.returncode,[(e["code"],e["location"],e["found"]) for e in j["errors"]])
F={"docs/adr/REC-1.md":rec(1,("Notes","A.")),"docs/n1.md":N,"docs/n2.md":N,"d/a.md":"See REC-9.\n","d/b.md":"Plain.\n"}
r=Repo("narrow",{**F,".tessera/registries.toml":conf(debt='exclude = ["d/**"]\n')}); chk(r,"landed"); r.git("checkout","-qb","t")
r.stage({".tessera/registries.toml":conf(debt='exclude = ["d/b.md"]\ndebt = ["d/a.md"]\n')}); chk(r,"pattern narrowed, debt entry added, alone"); r.commit("x")
r.stage({"n.txt":"1"}); chk(r,"then an unrelated file"); r.close()
r=Repo("alone",{**F,".tessera/registries.toml":conf()}); r.git("checkout","-qb","t")
r.stage({".tessera/registries.toml":conf(debt='debt = ["d/a.md"]\n')}); r.commit("x"); r.stage({"n.txt":"1"}); chk(r,"debt alone, then an unrelated file"); r.close()
