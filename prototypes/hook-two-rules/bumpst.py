from hand1 import *
def go(kind):
    d='debt = ["a.md"]\n' if kind=="debt" else ""
    f={".tessera/registries.toml":conf(glob=False,debt=d),"docs/adr/REC-1.md":"# a\n","a.md":"x\n"}
    r=Repo("bs",f)
    old={".tessera/registries.toml":conf(glob=False,debt=d,schema=14)}
    if kind=="item": old[".tessera/ignore.toml"]=ig(("E-CITE-UNKNOWN","a.md","REC-9",1))
    r.write(old); r.commit("as dev6 left it"); print("==",kind)
    r.stage({".tessera/registries.toml":conf(glob=False,debt=d)})
    def say(n):
        q=r.tessr("system","pre-commit"); print(n,"hook",q.returncode,[l[:260] for l in (q.stdout+q.stderr).splitlines() if "error[" in l or "next:" in l][:6])
    say("bump alone")
    if kind=="debt": q=r.tessr("fix"); print("fix",q.returncode,(q.stdout+q.stderr)[:200]); 
    else: r.write({".tessera/ignore.toml":None})
    r.git("add","-A"); say("removed beside the bump")
    r.git("reset","-q","--hard")
    if kind=="debt": r.stage({".tessera/registries.toml":conf(glob=False,schema=14)})
    else: r.stage({".tessera/ignore.toml":None})
    say("removed alone, before the bump"); r.close()
if __name__=="__main__":
    go("debt"); go("item")
