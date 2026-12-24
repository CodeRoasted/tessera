"""Adoption beside a repair, a registry not landed, a storage table in flight, a move to Local mode: check's exit against the hook's commit."""
from adopt import *
cfg=C%""
base=fresh("fl",{**F,".tessera/registries.toml":cfg}); base.t("setup","converge",ok=True); base.t("setup","hooks",ok=True); base.land()
def case(n,landed,change,files,main=True):
    for b in ("build","main"):
        r=base.copy("c",b); subprocess.run(["rm","-rf",str(r.p.parent/"oc.git")]); subprocess.run(["cp","-r",str(r.p.parent/"o.git"),str(r.p.parent/"oc.git")]); r.git("remote","set-url","origin",str(r.p.parent/"oc.git"))
        if landed!=cfg: r.w(".tessera/registries.toml",landed); r.land()
        r.w(".tessera/registries.toml",change)
        for f,t in files.items(): r.w(f,t)
        d=r.t("check"); r.git("add","-A"); r.t("setup","hooks"); c=r.sh("git commit -m x"); print(n,b,"check",d.code,re.findall("E-[A-Z-]+",d.t)[:3],"notice" if "notice[adopt]" in d.t else "","| commit",c.code,re.findall("E-[A-Z-]+",c.t)[:3])
g={"docs/dec/DEC-7.md":"# X"+B}; NEW=cfg+'\n[registries.neu]\nprefix = "NEU"\ntitle = "N"\ncounter_start = 1\n[registries.neu.storage]\nkind = "directory"\npath = "docs/neu"\n'
case("plain",cfg,cfg,g); case("repair",cfg.replace('title = "Req"','title = 7'),cfg,g); case("new registry",cfg,NEW,{"docs/neu/NEU-1.md":"# N\n"}); case("new registry, old candidate",cfg,NEW,g)
case("storage in flight",cfg,cfg.replace('file_name = "{n:03}-{title}.md"','file_name = "{n:03}-{title}.md"\nexclude = ["z.md"]'),{"docs/req/003-x.md":"# X\n"}); case("storage in flight, other",cfg,cfg.replace('file_name = "{n:03}-{title}.md"','file_name = "{n:03}-{title}.md"\nexclude = ["z.md"]'),g)
case("local",cfg,cfg.replace('remote = "origin"','remote = ""').replace('name = "landed"','name = "landed"\ndefault_branch = "main"'),g)
case("policy turned off, not landed",cfg,cfg.replace("adopt_on_commit = true","adopt_on_commit = false"),g); case("rows, one refused",cfg,cfg,{"docs/rul.md":F["docs/rul.md"]+"\n## RUL-3 — T\n\nz\n\n## RUL-2 — T\n\nz\n"}); case("rows, two",cfg,cfg,{"docs/rul.md":F["docs/rul.md"]+"\n## RUL-3 — T\n\nz\n\n## RUL-4 — T\n\nz\n"})
