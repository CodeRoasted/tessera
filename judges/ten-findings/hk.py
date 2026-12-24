"""A dev6 repository, green, citing after its own scope; then the bump by main and by the build."""
from lib import *
import glob
from scoped import CFG,F as F0
SRC["dev6"]=Path(glob.glob('/home/user/lab/dev6/lib/*/site-packages')[0])
cfg=CFG.replace("schema = 15","schema = 14")
def show(r,*a,n=9):
    d=r.t(*a); print(f"  [{r.b}] $ tessr {' '.join(a)} -> {d.code}\n"+"\n".join("     "+l for l in d.t.splitlines()[:n])); return d

r=fresh("hk",{**F0,".tessera/registries.toml":cfg,"n.md":"See priv::REQ-001 and REQ-001.\n"},"dev6"); r.t("setup","converge",ok=True); r.land()
for to in ("main","build"):
    u=r.copy("u-"+to,to); print(u.t("setup","hooks").t); print(u.sh("cat .git/hooks/pre-commit; git config core.hooksPath").t)
    u.w(".tessera/registries.toml",u.r(".tessera/registries.toml").decode().replace("schema = 14","schema = 15")); u.git("add","-A"); print(u.t("system","pre-commit").code, u.t("system","pre-commit").t[:600]); d=u.sh("git commit -m bump"); print(to,"commit",d.code,d.t[:500])
