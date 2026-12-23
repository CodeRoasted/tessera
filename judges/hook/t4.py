import sys; sys.path.insert(0,"/home/user/lab/verdict6"); sys.argv=["x","none"]; sys.dont_write_bytecode=True
import lib, json; lib.T="/home/user/lab/trials/hook-design"
from hand1 import *
def chk(r,w):
    for a in ([],["--changed"]):
        o=r.tessr("check","--tree","staged","--json",*a); j=json.loads(o.stdout)
        print(w,a,o.returncode,[(e["code"],e["location"],e["found"]) for e in j["errors"]])
F={"docs/adr/REC-1.md":rec(1,("Notes","A.")),"docs/n1.md":N,"docs/n2.md":N,"d/a.md":"See REC-9.\n","d/b.md":"Plain.\n"}
I=ig(("E-CITE-UNKNOWN","d/a.md","REC-9",1)); X=conf(debt='exclude = ["d/a.md"]\n'); DB=conf(debt='debt = ["d/a.md"]\n')
r=Repo("sw",{**F,".tessera/registries.toml":conf(),".tessera/ignore.toml":I}); chk(r,"item landed")
r.stage({".tessera/registries.toml":X}); chk(r,"exclude added alone")
r.stage({".tessera/registries.toml":X,".tessera/ignore.toml":"schema = 1\n"}); chk(r,"exclude added, item removed"); r.close()
r=Repo("sd",{**F,".tessera/registries.toml":DB}); chk(r,"debt landed")
r.stage({".tessera/ignore.toml":I}); chk(r,"item added alone")
r.stage({".tessera/ignore.toml":I,".tessera/registries.toml":conf()}); chk(r,"item added, debt removed"); r.close()
