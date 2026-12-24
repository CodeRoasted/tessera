"""Finding 7: landed x index x working tree configurations, a cited number granted elsewhere or never, online and off."""
from lib import *
from scoped import CFG
import itertools
b=sys.argv[1]; which=sys.argv[2:] 
V=CFG.split("[registries.req]")[0]; BR=V.replace('title = "Decisions"','title = 7'); LO=V.replace('remote = "origin"','remote = ""').replace('scope = "priv"','scope = "priv"\ndefault_branch = "main"')
G=V+'\n# comment\n'; conf={"valid":V,"other":G,"broken":BR,"local":LO}
def base(landed):
    r=fresh("fetch-"+b,{".tessera/registries.toml":V,"docs/dec/DEC-1.md":"# DEC-1 A\n","docs/dec/DEC-2.md":"# DEC-2 B\n","n.md":"n\n"},b); r.t("setup","converge",ok=True); r.land()
    if r.git("status","--porcelain"): r.land()
    subprocess.run(["git","clone","-q",str(r.p.parent/"o.git"),str(r.p.parent/"other")],env=env(b),check=True); o=R(r.p.parent/"other",b)
    m=o.t("mint","dec","Three","--json",ok=True); o.land("three"); r.git("pull","-q","--ff-only","origin","main")
    if landed!="valid": r.w(".tessera/registries.toml",conf[landed]); r.land()
    return r
for landed in ("valid","broken"):
    r0=base(landed)
    for idx,wt in itertools.product(["valid","broken","local","other"],repeat=2):
        if landed=="valid" and "broken" in (idx,wt) and "local" in (idx,wt): continue
        row=[]
        for cited in ("DEC-3","DEC-88"):
            for mode in ("online","offline"):
                r=r0.copy("c"); r.w("n.md",f"See {cited}.\n"); r.w(".tessera/registries.toml",conf[idx]); r.git("add","-A"); r.w(".tessera/registries.toml",conf[wt])
                if mode=="offline": r.git("config","remote.origin.url",str(r.p.parent/"gone.git"))
                for tr in ("staged","worktree"):
                    c=r.copy("d"); d=c.check("--tree",tr); row.append(f"{cited}/{mode[:3]}/{tr[:2]}:{d.code}:"+",".join(sorted({x[0].replace('REFUSED ','!') for x in d.f}))); 
        f=r0.copy("c"); f.w(".tessera/registries.toml",conf[idx]); f.git("add","-A"); f.w(".tessera/registries.toml",conf[wt]); d=f.t("system","fetch")
        print(f"landed={landed} index={idx} tree={wt} fetch={d.code}"+' '+str(re.findall('E-[A-Z-]+',d.t)[:1])+"\n    "+"\n    ".join(row))
