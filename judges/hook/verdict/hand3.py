from hand1 import *
def case(f):
    if __name__!='__main__' or only and f.__name__ not in only: return
    print("####",f.__name__)
    try: f()
    except Exception as e: import traceback; print("!!",f.__name__); traceback.print_exc(limit=3)
def base(name,secs,cite="See REC-1.1.\n",**k):
    return Repo(name,{".tessera/registries.toml":conf(**k),"docs/adr/REC-1.md":rec(1,*secs),"docs/n1.md":N,"docs/n2.md":N,"a.md":cite})
A,X=("Notes","Alpha body."),("Other","Beta body.")
@case
def green_to_red():
    r=base("g2r",(A,)); r.write({"docs/adr/REC-1.md":rec(1,X,A)}); r.commit("moved to .2")
    r.write({".tessera/ignore.toml":ig(("E-CITE-STALE","a.md","REC-1.1",1))}); r.commit("the item, landed")
    r.stage({"docs/adr/REC-1.md":rec(1,X,("Rewritten","Nothing of it."))}); show(r,"an ignored E-CITE-STALE; the section it moved to is rewritten")
    r.git("reset","-q","--hard"); r.stage({"docs/adr/REC-1.md":rec(1,X)}); show(r,"... removed")
    r.close()
@case
def editor():
    r=base("ed",(A,X)); r.write({".tessera/moves":"bad\n","b.md":"See REC-1.1.\n"}); r.commit("bad line")
    r.write({"docs/adr/REC-1.md":rec(1,X,A)})
    for o in ({}, {"n.md":"See REC-9.\n"}):
        e=r.check("worktree",True,units="utf-16",overlay=o or None); print("  editor",sorted(o),[key(x)[:2] for x in e["errors"]])
    r.close()
@case
def gitignore():
    r=base("gi",(A,X),"A [l](gone.md) here.\n"); r.stage({".gitignore":"gone.md\n"}); show(r,"dead link reworded by .gitignore")
    r.stage({".tessera/registries.toml":conf().replace('title = "D"','title = "E"')}); show(r,"... with a key too"); r.close()
@case
def tessera_touch():
    r=base("tt",(A,)); r.write({"docs/adr/REC-1.md":rec(1,X,A)}); r.commit("moved to .2")
    r.stage({"docs/adr/REC-1.md":rec(1,X,("Rewritten","Nothing of it."))}); show(r,"stale to identity, no .tessera/")
    r.stage({".tessera/registries.toml":conf().replace('title = "D"','title = "E"')}); show(r,"... with a key too"); r.close()
@case
def item_over_debt():
    r=base("iod",(A,),"See REC-9.\n",debt='debt = ["a.md"]\n'); show(r,"HEAD: debt")
    r.stage({".tessera/ignore.toml":ig(("E-CITE-UNKNOWN","a.md","REC-9",1))}); show(r,"an ignore item added alone for the debt finding")
    print(r.tessr("system","pre-commit").returncode, r.tessr("check","--tree","staged").stdout)
    r.commit("x"); show(r,"after"); r.close()
@case
def exclude_over_item():
    for k in ("exclude","history"):
        r=base("eoi",(A,),"See REC-9.\n"); r.write({".tessera/ignore.toml":ig(("E-CITE-UNKNOWN","a.md","REC-9",1))}); r.commit("item"); show(r,"HEAD: item")
        r.stage({".tessera/registries.toml":conf(debt=f'{k} = ["a.md"]\n')}); show(r,f"citations.{k} added alone over the item's file")
        r.close()
@case
def exclude_over_item_branch():
    r=base("eob",(A,),"See REC-9.\n"); r.write({".tessera/ignore.toml":ig(("E-CITE-UNKNOWN","a.md","REC-9",1))}); r.commit("item"); r.git("checkout","-qb","t")
    r.stage({".tessera/registries.toml":conf(debt='exclude = ["a.md"]\n')}); show(r,"on a branch"); r.commit("x"); r.stage({"n.txt":"1"}); show(r,"next commit there"); r.close()
@case
def waiting():
    """the landed exclusion of a.md replaced by debt on a branch, alone; then a commit that touches the configuration, or not"""
    r=base("wait",(A,),"See REC-9.\n",debt='exclude = ["a.md"]\n'); r.git("checkout","-qb","t")
    r.write({".tessera/registries.toml":conf(debt='debt = ["a.md"]\n')}); r.commit("lists alone"); show(r,"HEAD, own lists")
    r.stage({"n.txt":"1"}); show(r,"next commit, another file")
    r.stage({"n.txt":"1",".tessera/registries.toml":conf(debt='debt = ["a.md"]\n').replace('title = "D"','title = "E"')}); show(r,"next commit, a title and another file")
    r.close()
