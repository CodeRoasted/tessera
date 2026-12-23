import sys; sys.path.insert(0,"/home/user/lab/verdict6"); sys.argv=["x","none"]; sys.dont_write_bytecode=True
import lib; lib.T="/home/user/lab/trials/hook-design"
from hand1 import *
A,X=("Notes","Alpha body."),("Other","Beta body.")
def chk(r,w):
    for a in ([],["--changed"]):
        o=r.tessr("check","--tree","staged","--json",*a); import json; j=json.loads(o.stdout)
        print(w,a,o.returncode,[(e["code"],e["location"],e["message"][:170]) for e in j["errors"]])
def files(**k): return {".tessera/registries.toml":conf(**k),"docs/adr/REC-1.md":rec(1,A),"docs/adr/REC-2.md":rec(2,X),"docs/n1.md":N,"docs/n2.md":N,"a.md":"See REC-1.1.\n"}
for kind in ("item","debt"):
    for new,w in ((("Rewritten","Nothing of it."),"rewritten"),(None,"removed")):
        r=Repo(kind,files()); r.write({"docs/adr/REC-1.md":rec(1,X,A)}); r.commit("moved")
        r.write({".tessera/ignore.toml":ig(("E-CITE-STALE","a.md","REC-1.1",1))} if kind=="item" else {".tessera/registries.toml":conf(debt='debt = ["a.md"]\n')}); r.commit("accepted")
        chk(r,"HEAD "+kind); r.stage({"docs/adr/REC-1.md":rec(1,X,*([new] if new else []))}); chk(r,kind+" "+w); r.close()
r=Repo("cross",files()); r.write({"docs/adr/REC-1.md":rec(1,X),"docs/adr/REC-2.md":rec(2,X,A)}); r.git("add","-A")
o=r.tessr("fix","renumber","REC-1.1=REC-2.2"); print("renumber",o.returncode,o.stdout,o.stderr)
r.write({"a.md":"See REC-1.1.\n"}); r.commit("moved across"); chk(r,"cross HEAD")
r.write({".tessera/ignore.toml":ig(("E-CITE-STALE","a.md","REC-1.1",1))}); r.commit("item"); chk(r,"cross item")
r.stage({"docs/adr/REC-2.md":rec(2,X,("Rewritten","Nothing."))}); chk(r,"cross rewritten"); r.close()
bad="# REC-1 — D1\n\nIntro.\n\n## 1. One\n\nx\n\n## 1. Two\n\ny\n"
r=Repo("form",{**files(),"a.md":"See REC-1.3.\n"}); r.write({"docs/adr/REC-1.md":bad}); r.commit("bad"); chk(r,"form HEAD")
r.stage({"docs/adr/REC-1.md":bad.replace("Intro.","Intro.\n\nMore.")}); chk(r,"form line above")
r.stage({".tessera/registries.toml":conf().replace('title = "D"','title = "E"')}); chk(r,"form + key"); r.close()
