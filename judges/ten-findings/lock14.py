"""The release's landed configuration (schema 14, {label} between), then the build or main: is there a way out?"""
from lib import *
import glob
from scoped import CFG
SRC["dev6"]=Path(glob.glob('/home/user/lab/dev6/lib/*/site-packages')[0]); to=sys.argv[1]; SY="{PREFIX}-{label}-{n}: "
cfg=CFG.split("[registries.req]")[0].replace('shape = "number"\nsyntax = "{label}. "',f'shape = "code"\nsyntax = "{SY}"').replace("schema = 15","schema = 14")
F={".tessera/registries.toml":cfg,"docs/dec/DEC-1.md":"# DEC-1 One\n\n## DEC-A1-1: First\n\nText.\n","n.md":"See DEC-1.A1.\n"}
r=fresh("lock14"+to,F,"dev6"); r.t("setup","converge",ok=True); r.land(); print("dev6",r.check().code)
u=r.copy("u",to); u.t("setup","hooks")
def show(r,*a):
    d=r.t(*a); print(f"$ tessr {' '.join(a)} -> {d.code}\n"+"\n".join("   "+l for l in d.t.splitlines()[:12])); return d
show(u,"check"); show(u,"setup","hooks")
print("=== bump alone"); u.w(".tessera/registries.toml",cfg.replace("schema = 14","schema = 15")); show(u,"check"); d=u.sh("git commit -am bump"); print("commit",d.code,d.t[:800])
u.sh("git reset -q --hard origin/main"); print("=== bump with the syntax and the headings"); u.w(".tessera/registries.toml",cfg.replace("schema = 14","schema = 15").replace(SY,"{label}: ")); u.w("docs/dec/DEC-1.md","# DEC-1 One\n\n## A1: First\n\nText.\n"); show(u,"check"); d=u.sh("git commit -am bump"); print("commit",d.code,d.t[:800])
u.sh("git reset -q --hard origin/main"); print("=== the syntax first, at schema 14"); u.w(".tessera/registries.toml",cfg.replace(SY,"{label}: ")); u.w("docs/dec/DEC-1.md","# DEC-1 One\n\n## A1: First\n\nText.\n"); show(u,"check"); d=u.sh("git commit -am syntax"); print("commit",d.code,d.t[:800])
