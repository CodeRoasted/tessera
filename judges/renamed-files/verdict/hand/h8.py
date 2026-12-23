from common import *
HZ=0
@sc
def shallow_ledger():
    "full branch, Ledger fetched at depth 1; an entry that needs the records; the printed next run"
    r=base("sg"); r.mv("a","c"); r.t("sync",show=False); r.c("s"); r.x("git rm -q docs/notes/loose.md"); r.c("rm"); r.w("c",text("aa",600,True).replace("w1","W1")); r.c("ed"); codes(r,"default")
    r.x("git clone -q file://%s ../q"%(r.root/"remote.git")); q=r.root/"q"
    r.x("git fetch -q --depth 1 origin 'refs/tessera/*:refs/tessera/*'",cwd=q); print(r.x("cat .git/shallow; git rev-parse --is-shallow-repository",cwd=q).stdout)
    if HZ: pass
    r.v=1; p=r.t("check --tree default",cwd=q); 
    m=re.search(r"next: (.*)",p.stdout+p.stderr); print("NEXT",m and m[1])
    for i in range(2):
        if m: r.x(m[1],cwd=q,ok=True,show=True); p=r.t("check --tree default",cwd=q); m=re.search(r"next: (git .*)",p.stdout+p.stderr)
    r.t("sync",cwd=q); r.t("check --tree default",cwd=q)
@sc
def missing_ledger():
    "a Ledger commit object removed; the printed next run"
    r=base("mg"); r.mv("a","c"); r.t("sync",show=False); r.c("s"); r.x("git rm -q docs/notes/loose.md"); r.c("rm"); r.w("c",text("aa",600,True).replace("w1","W1")); r.c("ed")
    r.x("rm -rf .git/tessera/index*",ok=True); print(r.x("git for-each-ref refs/tessera").stdout); L=r.x("git for-each-ref --format='%(refname)' refs/tessera | grep notes | head -1").stdout.strip(); par=r.x("git rev-list "+L).stdout.split()[1]; print(r.x("ls .git/tessera").stdout); r.x(f"git unpack-objects -q < /dev/null",ok=True); r.x(f"rm -f .git/objects/{par[:2]}/{par[2:]}"); print(par, r.x(f"git cat-file -t {par}",ok=True).stderr)
    r.v=1; r.t("check --tree default"); r.x("git fsck",ok=True,show=True); r.t("sync"); r.t("check --tree default")
@sc
def horizon_ledger():
    "the Horizon at B's parent, a clone shallow there, its Ledger at depth 1: the printed next run"
    r=base("hl"); st=r.x("git rev-parse HEAD~1").stdout.strip(); r.x(f"git push -q origin {st}^:refs/tags/behind",ok=True); r.cfg=r.cfg+f'\n[horizon]\nstart = "{st}"\n'; r.w(".tessera/registries.toml",r.cfg%SHAPE); r.c("hz")
    r.mv("a","c"); r.t("sync",show=False); r.c("s"); r.x("git rm -q docs/notes/loose.md"); r.c("rm"); r.w("c",text("aa",600,True).replace("w1","W1")); r.c("ed"); codes(r,"default")
    U="file://%s"%(r.root/"remote.git")
    r.x(f"git clone -q --shallow-exclude=behind --no-tags {U} ../q"); q=r.root/"q"; r.x("git fetch -q --depth 1 origin '+refs/tessera/*:refs/tessera/*'",cwd=q); r.x("git fetch -q --shallow-exclude=behind origin main",cwd=q,ok=True)
    print(r.x("git for-each-ref; cat .git/shallow; git log --oneline | wc -l",cwd=q).stdout)
    r.v=1; r.t("sync",cwd=q); r.t("check --tree default",cwd=q); r.x("git fetch --unshallow",cwd=q,ok=True,show=True); r.t("check --tree default",cwd=q)
for k,f in S.items():
    if not only or k in only: print("######",k,":",f.__doc__,f"[{b}]"); f()
