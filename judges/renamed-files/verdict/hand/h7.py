from common import *
@sc
def one_name():
    "one old name lent to a series of new entries, each passing at 600 with no Owner"
    r=base("on"); 
    for k in range(3):
        r.x("git checkout -q main"); r.mv("a" ,f"away{k}"); r.t("sync",show=False); r.c("s"); r.w("a",text(f"nn{k}",600)); r.c("new"); p=r.t("adopt docs/notes/a.md",show=False); print("  ",(p.stdout+p.stderr)[:60]); r.c("ad"); codes(r,"default",f"new {k}")
    print(r.list("default",0))
@sc
def twostep_copy():
    "a copy adopted, then rewritten in whole"
    r=base("tc"); r.w("cp",text("aa",600,True)); r.t("adopt docs/notes/cp.md",show=False); r.c("copy"); codes(r,"default"); r.w("cp",text("zz",600)); r.c("rw"); codes(r,"default","rewritten")
for k,f in S.items():
    if not only or k in only: print("######",k,":",f.__doc__,f"[{b}]"); f()
