from adopt import *
F2={**F,"docs/req/001-one.md":"# One\n\n## Why\n\nx\n","docs/req/002-two.md":"# Two\n\n## Why\n\nx\n"}
S='\n[registries.req.shape]\nmax_lines = 9\n[[registries.req.shape.sections]]\ntitle = "Why"\n'
base=fresh("shp",{**F2,".tessera/registries.toml":C%""+S}); base.t("setup","converge",ok=True); base.t("setup","hooks",ok=True); base.land()
for n,files in {"well formed":{"docs/req/003-c.md":"# C\n\n## Why\n\nx\n"},"section missing":{"docs/req/003-c.md":"# C\n"},"too long":{"docs/req/003-c.md":"# C\n\n## Why\n"+"x\n\n"*8},"foreign heading":{"docs/dec/loose.md":"# DEC-40 X\n\n## 1. F\n\nx\n"},"broken link":{"docs/req/003-c.md":"# C\n\n## Why\n\n[x](no.md)\n"}}.items():
    r=base.copy("c"); subprocess.run(["rm","-rf",str(r.p.parent/"oc.git")]); subprocess.run(["cp","-r",str(r.p.parent/"o.git"),str(r.p.parent/"oc.git")]); r.git("remote","set-url","origin",str(r.p.parent/"oc.git"))
    for f,t in files.items(): r.w(f,t)
    d=r.t("check"); r.git("add","-A"); c=r.sh("git commit -m x"); print(n,"check",d.code,d.t.splitlines()[0],"| commit",c.code,re.findall("E-[A-Z-]+",c.t))
