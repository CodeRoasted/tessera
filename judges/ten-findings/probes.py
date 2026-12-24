"""Hand probes: own scope at line start untracked by sync, a changed scope with a warm record, dups, fields, links, mode change committed."""
from scoped import *
b="build"; sh=lambda r,*a,n=6:(lambda d:print(f"$ tessr {' '.join(a)} -> {d.code}\n"+"\n".join("    "+l[:230] for l in d.t.splitlines()[:n])))(r.t(*a))
r=fresh("pr",{**F,"n.md":"See DEC-1.1.\n"},b); r.t("setup","converge",ok=True); r.land()
print("== draft after own scope, tracked, untracked, .txt, line start; validated"); r.git("switch","-q","-c","work"); r.t("draft","start",ok=True); r.commit("d"); m=r.t("mint","dec","New","--json",ok=True).out; i=json.loads(m)["id"]; print(i)
for f in("u.md","u.txt"): r.w(f,f"priv::{i} and (priv::{i}.1) x::{i} a::priv::{i} `priv::{i}`\n[l](priv::{i})\n")
r.w("t.md",f"priv::{i}\n"); r.git("add","-A"); r.git("reset","-q","u.md","u.txt"); r.git("commit","-q","--no-verify","-m","w"); r.git("push","-q","origin","work")
d=r.t("draft","stop","--plan"); print(d.t[-900:]); g=re.search(r"tessr draft stop --digest \S+",d.t)
if g: print(r.sh(g[0]).t[:700])
for f in("u.md","u.txt","t.md"): print(f,r.r(f))
