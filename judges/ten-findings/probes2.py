from scoped import *
b=sys.argv[1]; sh=lambda r,*a,n=6:(lambda d:print(f"$ tessr {' '.join(a)} -> {d.code}\n"+"\n".join("    "+l[:260] for l in d.t.splitlines()[:n])))(r.t(*a))
r=fresh("pq",{**F,"n.md":"priv::REQ-001 pub::REQ-001\npub::REQ-001\n"},b); r.t("setup","converge",ok=True); r.land(); print("== scope priv"); sh(r,"check",n=14)
print("== scope renamed to pub, warm record"); r.w(".tessera/registries.toml",CFG.replace('scope = "priv"','scope = "pub"')); r.land(); sh(r,"check",n=14); sh(r,"fix"); print(r.r("n.md"))
print("== mode change committed, not landed"); r.w(".tessera/registries.toml",CFG); r.w("n.md","See DEC-2.\n"); r.land()
r.git("switch","-q","-c","mv"); r.w(".tessera/registries.toml",CFG.replace('remote = "origin"','remote = ""').replace('scope = "priv"','scope = "priv"\ndefault_branch = "main"')); r.commit("local"); r.w("n.md","See DEC-88.\n"); sh(r,"check"); sh(r,"system","fetch"); sh(r,"check","--tree","staged")
