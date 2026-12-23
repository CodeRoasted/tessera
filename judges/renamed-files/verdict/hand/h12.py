from common import *
C2=CFG.replace("[allocator]",'''[registries.jobs]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.jobs.storage]
kind = "file"
path = "docs/jobs.md"

[registries.jobs.rows]
on = "heading"
level = 2

[allocator]''')
SH='''
[registries.notes.shape]
enforce = "new"
cited_from = ["notes"]
'''
@sc
def row_cites():
    "an old row citing NOTE-1, moved in its file, unedited; an old unregistered page renamed onto a held name in one commit"
    r=R(b,"rc",verbose=False); A="## JOB-1 — one\n\nIt leans on NOTE-1 here.\n"; B="## JOB-2 — two\n\nplain words of two\nand more words\nand yet more words\n"
    r.start({"NOTE-1":"# One\n","docs/jobs.md":"# Jobs\n\n"+A+"\n"+B,"docs/free.md":"# Free\n\nLeans on NOTE-1 too.\n","docs/held.md":"# Held\n\nx\n"},[],cfg=C2,shape=None); r.t("sync",show=False); r.w(".tessera/registries.toml",C2%SH); r.c("shape"); codes(r,"default","at B")
    r.w("docs/jobs.md","# Jobs\n\n"+B+"\n"+A); r.c("row moved"); codes(r,"default","row moved"); r.x("git checkout -q HEAD~1 -- docs/jobs.md"); r.c("back"); codes(r,"default","file put back")
    r.x("git mv -f docs/free.md docs/held.md"); r.c("onto held"); codes(r,"default","page onto a held name")
for k,f in S.items():
    if not only or k in only: print("######",k,":",f.__doc__,f"[{b}]"); f()
