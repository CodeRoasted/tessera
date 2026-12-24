"""An Entry whose recorded text lay in the excluded folder at B, put back after B and edited: its room, under "all" and "named"; and who gains by the folder."""
import sys; sys.path.insert(0,"/home/user/lab/verdict7/hand"); sys.argv=["d","new"]; from common import *
for mode in ('exclude = ["archive/**"]\n','candidates = "named"\nexclude = ["archive/**"]\n'):
    print("==",mode.split("\n")[:-1]); C_=CFG.replace('path = "docs/notes"\n','path = "docs/notes"\n'+mode); X=text("xx",600,True)
    r=R("new","d",verbose=False); r.start({"NOTE-1":text("aa",600,True),"NOTE-2":X,"docs/notes/archive/big.md":text("zz",900,True)},[],shape=None,cfg=C_); r.x("mkdir -p docs/notes/archive; git mv docs/notes/NOTE-2.md docs/notes/archive/two.md"); r.c("archived"); r.w(".tessera/registries.toml",C_%SHAPE); r.c("shape"); codes(r,"default","B")
    r.x("git mv docs/notes/archive/two.md docs/notes/NOTE-2.md"); r.c("back"); codes(r,"default","NOTE-2 brought back unedited")
    r.w("NOTE-2",X.replace("xx","xy")); r.c("edit"); codes(r,"default","edited, same size")
    r.w("NOTE-2",X); r.c("undo"); big=text("zz",900,True)
    r.w("NOTE-1",big); r.c("over"); codes(r,"default","NOTE-1 (600 at B) holds the archive's 900 bytes, unedited"); r.w("NOTE-1",big.replace("zz","zy")); r.c("edit"); codes(r,"default","then edited, 900 bytes")
    r.w("NOTE-1",text("aa",600,True)); r.w("NOTE-3",big.replace("zz","zy")); r.t("adopt docs/notes/NOTE-3.md",show=False); r.c("new"); codes(r,"default","a new NOTE-3 from the archive's text, edited")
