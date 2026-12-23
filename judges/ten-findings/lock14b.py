from lib import *
import glob
from scoped import CFG
SRC["dev6"]=Path(glob.glob('/home/user/lab/dev6/lib/*/site-packages')[0]); to=sys.argv[1]; SY="{PREFIX}-{label}-{n}: "
cfg=CFG.split("[registries.req]")[0].replace('shape = "number"\nsyntax = "{label}. "',f'shape = "code"\nsyntax = "{SY}"').replace("schema = 15","schema = 14")
F={".tessera/registries.toml":cfg,"docs/dec/DEC-1.md":"# DEC-1 One\n\n## DEC-A1-1: First\n\nText.\n","n.md":"See DEC-1.A1.\n"}
r=fresh("lock14c"+to,F,"dev6"); r.t("setup","converge",ok=True); c=r.land(); cfg+=f'\n[identity]\nbaseline = "{c}"\n'; r.w(".tessera/registries.toml",cfg); print("dev6",r.t("check","--tree","worktree").t[:500]); r.land()
r.t("setup","hooks"); print("dev6 landed",r.check().code)
u=r.copy("u",to)
def show(r,*a):
    d=r.t(*a); print(f"$ tessr {' '.join(a)} -> {d.code}\n"+"\n".join("   "+l for l in d.t.splitlines()[:12])); return d
new=cfg.replace("schema = 14","schema = 15")
print("=== bump alone"); u.w(".tessera/registries.toml",new); show(u,"check"); d=u.sh("git commit -am bump"); print("commit",d.code,d.t[:500])
if d.code==0: u.sh("git push -q origin HEAD:main"); show(u,"check"); show(u,"resolve","DEC-1.A1")
