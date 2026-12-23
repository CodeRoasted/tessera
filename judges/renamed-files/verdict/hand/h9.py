from common import *
C2=CFG.replace("[allocator]",'''[registries.docs]
prefix = "DOC"
title = "Docs"
counter_start = 1

[registries.docs.storage]
kind = "directory"
path = "docs/pages"

[allocator]''')
SH='''
[registries.notes.shape]
enforce = "new"
cited_from = ["notes"]
'''
def mk(n):
    r=R(b,"cf",verbose=False); r.start({"NOTE-1":"# One\n","docs/pages/a.md":"# Page a\n\nIt leans on NOTE-1 here.\n","docs/pages/held.md":"# Page held\n\nnothing\n"},[],cfg=C2,shape=None); r.t("sync",show=False); p=r.t("adopt docs/pages/a.md",show=False); assert p.returncode==0,p.stderr; r.c("ad"); r.w(".tessera/registries.toml",C2%SH); r.c("shape"); codes(r,"default",n+": at B"); return r
@sc
def cited():
    "an old page citing NOTE-1, from which cited_from now bars it; renamed, never edited"
    for how in ("merge","squash","rebase"):
        r=mk("plain rename"); r.branch("w"); r.x("git mv docs/pages/a.md docs/pages/z.md"); r.c("mv",push=False); codes(r); r.land("w",how); codes(r,"default",how)
        r=mk("onto a held name"); r.branch("w"); r.x("git rm -q docs/pages/held.md"); r.c("rm",push=False); r.x("git mv docs/pages/a.md docs/pages/held.md"); r.c("mv",push=False); codes(r); r.t("sync",show=False); r.c("s",push=False); r.land("w",how); codes(r,"default",how)
        if how=="squash": r.v=1; r.t("check --tree default"); r.v=0
    r=mk("deleted, put back"); r.x("git rm -q docs/pages/a.md"); r.c("rm"); r.w("docs/pages/a.md","# Page a\n\nIt leans on NOTE-1 here.\n"); r.c("back"); codes(r,"default")
for k,f in S.items():
    if not only or k in only: print("######",k,":",f.__doc__,f"[{b}]"); f()
