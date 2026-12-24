from h1 import *
def go(note,files,base={},rm=(),**k):
    r=mk("rt",{"docs/adr/REC-1.md":rec(1,A,X),"README.md":"x\n",**base},**k); r.stage(files)
    for p in rm: r.git("rm","-q","-r",p)
    show(r,note); print("   hook",r.tessr("system","pre-commit").returncode); r.close()
@case
def kinds():
    D=" <!-- tessr:ignore kept as written -->"
    go("link to a file to come + directive",{"a.md":"A [l](gone.md) here."+D+"\n"})
    go("candidate with no number + directive",{"docs/adr/notes.md":"# Notes"+D+"\n"})
    go("retitle: directive in the citing file, same commit",{"docs/adr/REC-1.md":rec(1,X,A),"a.md":"See REC-1.1."+D+"\n"},base={"a.md":"See REC-1.1.\n"})
    go("conflict-free name duplicate + directive",{"docs/n2.md":N+"| Engine | x |"+D+"\n"},base={"docs/n1.md":N+"| Engine | x |\n"})
    go("link to built file, untracked pattern beside",{"a.md":"A [l](gen/o.md) here.\n",".tessera/registries.toml":conf(extra='[links]\nuntracked = ["gen/**"]\n')})
@case
def untracked_first():
    r=mk("uf",{"docs/adr/REC-1.md":rec(1,A)}); r.stage({".tessera/registries.toml":conf(extra='[links]\nuntracked = ["gen/**"]\n')}); show(r,"links.untracked alone"); r.commit("x"); r.stage({"a.md":"A [l](gen/o.md) here.\n"}); show(r,"then the link"); r.close()
@case
def exclude_first():
    r=mk("ef",{"docs/adr/REC-1.md":rec(1,A)}); r.stage({".tessera/registries.toml":conf(top='exclude = ["notes.md"]\n')}); show(r,"storage.exclude alone"); r.commit("x"); r.stage({"docs/adr/notes.md":"# Notes\n"}); show(r,"then the file"); r.close()
@case
def fix_in_merge():
    """what the merge hook's next: does"""
    from c4 import merge,hooks
    r=mk("fm",{"docs/adr/REC-1.md":rec(1,A),"a.md":"See REC-1.1.\n"}); r.write({"docs/adr/REC-1.md":rec(1,X,A)}); r.write({".tessera/registries.toml":conf(debt='debt = ["a.md"]\n')}); r.commit("m"); r.git("checkout","-qb","t"); r.write({"t":"1"}); r.commit("t"); r.git("checkout","-q","main"); r.write({".tessera/registries.toml":conf(debt='debt = ["a.md"]\n').replace('title = "D"','title = "E"')}); r.commit("k"); r.git("checkout","-q","t"); r.stop(); hooks(r); print(merge(r).returncode); q=r.tessr("fix"); print("fix:",q.returncode,q.stdout,q.stderr); print(r.git("diff")); print("again:",r.tessr("system","pre-merge-commit").returncode); r.close()
@case
def ignored_merge_remedy():
    from c4 import merge,hooks
    r=mk("im",{"docs/adr/REC-1.md":rec(1,A),"a.md":"See REC-1.1.\n"}); r.write({"docs/adr/REC-1.md":rec(1,X,A)}); r.commit("0"); r.write({".tessera/ignore.toml":ig(("E-CITE-STALE","a.md","REC-1.1",1))}); r.commit("m"); r.git("checkout","-qb","t"); r.write({"t":"1"}); r.commit("t"); r.git("checkout","-q","main"); r.write({".tessera/registries.toml":conf().replace('title = "D"','title = "E"')}); r.commit("k"); r.git("checkout","-q","t"); r.stop(); hooks(r); print(merge(r).returncode); r.git("rm","-qf",".tessera/ignore.toml"); print("item removed as told; merge hook",r.tessr("system","pre-merge-commit").returncode,"full:",r.tessr("check","--tree","staged").stdout[:300]); r.close()
