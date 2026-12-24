"""A dev6 repository, green, citing after its own scope; then the bump by main and by the build."""
from lib import *
import glob
from scoped import CFG,F as F0
SRC["dev6"]=Path(glob.glob('/home/user/lab/dev6/lib/*/site-packages')[0])
cfg=CFG.replace("schema = 15","schema = 14")
def show(r,*a,n=9):
    d=r.t(*a); print(f"  [{r.b}] $ tessr {' '.join(a)} -> {d.code}\n"+"\n".join("     "+l for l in d.t.splitlines()[:n])); return d
for name,line in (("padded","See priv::REQ-001.\n"),("width","See priv::REQ-0001.\n"),("unknown padded","See priv::REQ-099.\n"),("draft","See priv::DEC-draft-3f9a1c-1.\n"),("in url","See http://e.com/priv::REQ-001\n")):
    r=fresh("bump",{**F0,".tessera/registries.toml":cfg,"n.md":line},"dev6"); r.t("setup","converge",ok=True); c=r.land(); r.w(".tessera/registries.toml",cfg+f'\n[identity]\nbaseline = "{c}"\n'); r.land(); print("=====",name,"dev6",r.check().code, r.check().f)
    for to in("main","build"):
        u=r.copy("u-"+to,to); u.t("setup","hooks"); u.w(".tessera/registries.toml",u.r(".tessera/registries.toml").decode().replace("schema = 14","schema = 15")); u.git("add","-A")
        show(u,"check","--tree","staged"); d=u.sh("git commit -m bump"); print("  commit",d.code,d.t[:400])
        if to=="build":
            u.git("reset","-q","--soft","origin/main"); f=show(u,"fix"); print("   n.md:",u.r("n.md")); u.git("add","-A"); d=u.sh("git commit -m bump"); print("  commit bump+fix",d.code,d.t[:700])
            if d.code==0: u.sh("git push -q origin HEAD:main"); show(u,"check",n=4)
