from common import *
def val(r):
    p=r.t("draft stop --plan --json",show=False); m=re.search(r'"digest": ?"([^"]+)"',p.stdout); print("    plan",p.returncode,re.findall(r"E-[A-Z-]+",p.stdout+p.stderr)[:4]); 
    if m: q=r.t(f"draft stop --digest {m[1]}",show=False); print("    stop",q.returncode); r.c("validated",push=False)
@sc
def drafted_held():
    "a drafting branch renames a onto loose, main holds it; also adopts a moved, unedited b2"
    for how in ("merge","squash"):
        r=base("dh",{"a":text("aa",600,True),"b":text("bb",550,True),"loose":text("lo",600,True),"y":text("yy",600,True)}); r.branch("w"); r.t("draft start",show=False); r.x("git rm -q docs/notes/loose.md"); r.c("rm",push=False); r.mv("a","loose"); r.mv("y","y2"); r.t("adopt docs/notes/y2.md",show=False); r.c("ad",push=False)
        codes(r); q=r.t("sync",show=False); print("   sync",(q.stdout+q.stderr).strip()[-300:]); r.x("git add -A; git commit -q --allow-empty -m s"); val(r); codes(r,label="validated"); r.land("w",how); codes(r,"default",how); print("  ",r.list("default",0)); r.t("sync",show=False); r.c("s"); codes(r,"default","recorded"); r.w("y2",text("yy",600,True).replace("w1","W1")); codes(r,label="y2 edited 600"); r.w("y2",text("yy",601,True)); codes(r,label="y2 601")
@sc
def section():
    "an old text over the section cap moved from a to b, within b's size"
    r=base("sm"); a=(r.d/"docs/notes/a.md").read_text(); k=re.search(r"## Kept\n\n.*\n\n",a)[0]; r.w("a",a.replace(k,"")); r.w("b",text("bb",380)+"\n"+k); codes(r,label="moved into b"); r.w("b",text("bb",550,True)+"\n"+k); codes(r,label="added to b")
@sc
def other_side():
    "loose renamed on a branch while main adopts it at its old place"
    for how in ("merge","squash","rebase"):
        r=base("os"); r.branch("w"); r.mv("loose","l2"); r.x("git push -q origin w"); r.x("git checkout -q main"); r.t("adopt docs/notes/loose.md",show=False); r.c("ad"); r.x("git checkout -q w"); codes(r); r.land("w",how); codes(r,"default",how); print("  ",r.list("default",0)); r.t("sync",show=False); r.c("s"); r.w("l2",text("lo",600,True).replace("w1","W1")); codes(r,label="edited 600"); r.w("l2",text("lo",601,True)); codes(r,label="601")
for k,f in S.items():
    if not only or k in only: print("######",k,":",f.__doc__,f"[{b}]"); f()
