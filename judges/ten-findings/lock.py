"""A landed configuration with {label} between two identity fields: green under main, then the build."""
from lib import *
from scoped import CFG
SY=sys.argv[1] if len(sys.argv)>1 else "{PREFIX}-{label}-{n}: "
cfg=CFG.split("[registries.req]")[0].replace('shape = "number"\nsyntax = "{label}. "',f'shape = "code"\nsyntax = "{SY}"')
def lit(l,n): return SY.replace("{PREFIX}","DEC").replace("{label}",l).replace("{n:03}","%03d"%n).replace("{n}",str(n))
F={".tessera/registries.toml":cfg,"docs/dec/DEC-1.md":f"# DEC-1 One\n\n## {lit('A1',1)}First\n\nText.\n\n## {lit('B2',1)}Second\n\nTwo.\n","n.md":"See DEC-1.A1.\n"}
r=fresh("lock",F,"main"); print(r.t("setup","converge").t[:300]); r.t("setup","hooks"); r.land()
def show(r,*a):
    d=r.t(*a); print(f"[{r.b if isinstance(r.b,str) else r.b}] $ tessr {' '.join(a)} -> {d.code}\n"+"\n".join("   "+l for l in d.t.splitlines()[:14])); return d
show(r,"check"); show(r,"resolve","DEC-1.A1")
u=r.copy("u","build")
for a in (["check"],["check","--tree","staged"],["status"],["mint","dec","X"],["system","fetch"],["fix"],["setup","upgrade","--plan"],["init"],["resolve","DEC-1.A1"],["brief","DEC-1"]): show(u,*a)
u.w("n.md","See DEC-1.A1. ok\n"); d=u.sh("git commit -am x"); print("commit ->",d.code,d.t[:900])
print("--- the repair: another syntax, documents rewritten")
new='{label}: '
u.w(".tessera/registries.toml",cfg.replace(SY,new)); show(u,"check")
t=u.r("docs/dec/DEC-1.md").decode().replace(lit('A1',1),"A1: ").replace(lit('B2',1),"B2: "); u.w("docs/dec/DEC-1.md",t); show(u,"check"); d=u.sh("git commit -am repair"); print("commit ->",d.code,d.t[:900]); d=u.sh("git push origin HEAD:main"); show(u,"check"); show(u,"status")
