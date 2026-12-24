from hand1 import *
S='[registries.adr.shape]\nmax_entries = 1\n'
T=lambda **k: conf(glob=False,**k).replace('title = "D"','title = "D"\nlifetime = "temporary"')
def go(note,files,bad,change,cfg=None):
    r=Repo("mo",{".tessera/registries.toml":cfg or conf(glob=False),"README.md":"x\n",**files})
    if bad: r.write(bad); r.commit("bad")
    r.stage(change); show(r,note); r.close()
if __name__=="__main__":
    R={"docs/adr/REC-1.md":rec(1,("A","x")),"docs/adr/REC-2.md":rec(2,("A","y"))}
    go("target added without heading",R,{"a.md":"A [l](target.md#part).\n"},{"target.md":"# T\n"})
    go("prefix",R,{"docs/adr/REC-2.md":None},{".tessera/registries.toml":conf(glob=False,prefix="DEC")})
    go("one more",{**R,"docs/adr/REC-3.md":rec(3)},{".tessera/registries.toml":T(shape=S)},{"docs/adr/REC-draft-abc123-1.md":"# REC-draft-abc123-1 — D\n"},T())
    go("one less",{**R,"docs/adr/REC-3.md":rec(3)},{".tessera/registries.toml":T(shape=S)},{"docs/adr/REC-3.md":None},T())
    go("item stale, a key",R,{".tessera/ignore.toml":ig(("E-CITE-UNKNOWN","README.md","REC-9",1))},{".tessera/registries.toml":conf(glob=False).replace('title = "D"','title = "E"')})
