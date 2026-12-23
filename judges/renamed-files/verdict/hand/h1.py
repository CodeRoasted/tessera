from common import *
@sc
def named_exclude():
    "named storage; a document under an excluded folder at B is moved to a template name, unedited, adopted"
    cfg=CFG.replace('path = "docs/notes"\n','path = "docs/notes"\ncandidates = "named"\nexclude = ["archive/**"]\n')
    r=base("ne",{"NOTE-1":text("aa",600,True),"docs/notes/archive/old.md":text("ar",600,True),"plain":text("pl",600,True)},[],cfg=cfg)
    codes(r,"default"); r.x("git mv docs/notes/archive/old.md docs/notes/NOTE-50.md"); r.c("mv"); p=r.t("adopt docs/notes/NOTE-50.md",show=False); print("   ",(p.stdout+p.stderr).strip()[:200]); r.c("ad"); codes(r,"default","excluded doc moved+adopted")
    r.x("git mv docs/notes/plain.md docs/notes/NOTE-51.md"); r.c("mv"); p=r.t("adopt docs/notes/NOTE-51.md",show=False); print("   ",(p.stdout+p.stderr).strip()[:200]); r.c("ad"); codes(r,"default","unnamed doc moved+adopted")
@sc
def reuse():
    "a moved to c, a new document written at a, adopted on the branch; landed each way"
    for how in ("ff","merge","squash","rebase"):
        r=base("reuse"); r.branch("w"); r.mv("a","c"); r.w("a","# Subject new\n\n**Owner:** x\n"); r.c("new a",push=False); codes(r)
        p=r.t("adopt docs/notes/a.md",show=False); print("   ",(p.stdout+p.stderr).strip().splitlines()[0][:300]); r.c("ad",push=False); codes(r); print("  ",r.list("staged",0)); 
        p=r.t("sync",show=False); r.c("s",push=False); codes(r,label="after sync"); r.land("w",how); codes(r,"default",how); print("  ",r.list("default",0))
@sc
def held_name():
    "a renamed onto loose, which main holds"
    for how in ("ff","merge","squash","rebase"):
      for sync in (0,1):
        r=base("held"); r.branch("w"); r.x("git rm -q docs/notes/loose.md"); r.c("rm",push=False); r.mv("a","loose"); codes(r)
        if sync: p=r.t("sync",show=False); print("   ",p.stdout.strip().splitlines()[-4:]); r.c("s",push=False); codes(r,label="after sync")
        r.land("w",how); codes(r,"default",f"{how} sync={sync}"); print("  ",r.list("default",0))
        if not sync and how=="squash":
            r.v=1; r.t("check --tree default"); r.t("relink NOTE-1 docs/notes/loose.md"); r.c("rl"); r.v=0; codes(r,"default"); r.t("sync"); r.c("s"); codes(r,"default"); print("  ",r.list("default",0))
@sc
def held_edit():
    "the same with an edit after, and with git mv -f in one commit"
    for how in ("one-commit","edit-after"):
        r=base("heldedit"); r.branch("w")
        if how=="one-commit": r.mv("a","loose",f="-f")
        else: r.x("git rm -q docs/notes/loose.md"); r.c("rm",push=False); r.mv("a","loose"); r.w("loose",text("aa",600,True).replace("w1","W1")); r.c("ed",push=False)
        r.v=1; print(how); r.t("check --tree staged"); r.v=0; p=r.t("sync",show=False); r.c("s",push=False); codes(r,label="after sync"); r.land("w","squash"); codes(r,"default"); print("  ",r.list("default",0))
@sc
def rename_edit():
    "rename plus edit in one commit: under the cap, at old size, over, shrinking; the printed relink run; recorded or not"
    for n in (300,600,601,500):
        r=base("re"); r.branch("w"); r.mv("a","c",commit=False); t=text("aa",n,n>=500); t=t.replace("# Subject aa","# Subject AA"); r.w("c",t); r.c("mv+ed",push=False); codes(r,label=f"{n}")
        r.t("relink NOTE-1 docs/notes/c.md",show=False); r.c("rl",push=False); codes(r,label=f"{n} relinked"); r.land("w","squash"); codes(r,"default",f"{n} landed"); r.t("sync"); r.c("s"); codes(r,"default",f"{n} recorded")
for k,f in S.items():
    if not only or k in only: print("######",k,":",f.__doc__,f"[{b}]"); f()
