from common import *
@sc
def pending():
    "an Entry deleted before the Horizon: the full clone and one shallow at the Horizon"
    r=base("pd"); r.x("git rm -q docs/notes/a.md"); r.c("rm a"); r.w("x.txt","1"); r.c("x"); r.w("x.txt","2"); r.c("y"); st=r.x("git rev-parse HEAD").stdout.strip(); r.x(f"git push -q origin {st}^:refs/tags/behind"); r.w(".tessera/registries.toml",(r.cfg+f'\n[horizon]\nstart = "{st}"\n')%SHAPE); r.c("hz"); r.t("sync",show=False)
    U="file://%s"%(r.root/"remote.git"); r.x(f"git clone -q --shallow-exclude=behind --no-tags {U} ../q"); q=r.root/"q"; r.t("sync",show=False,cwd=q)
    codes(r,"default","full"); print("  ",r.list("default",0)); codes(r,"default","shallow",cwd=q); print("  ",r.list("default",0,cwd=q))
@sc
def pending_move():
    "an Entry's file renamed before the Horizon, unedited, the move never recorded"
    r=base("pm"); r.mv("a","c"); r.w("docs/x.txt","1"); r.c("x"); r.w("docs/x.txt","2"); r.c("y"); st=r.x("git rev-parse HEAD").stdout.strip(); r.x(f"git push -q origin {st}^:refs/tags/behind"); r.w(".tessera/registries.toml",(r.cfg+f'\n[horizon]\nstart = "{st}"\n')%SHAPE); r.c("hz")
    U="file://%s"%(r.root/"remote.git"); r.x(f"git clone -q --shallow-exclude=behind --no-tags {U} ../q"); q=r.root/"q"; r.x("git fetch -q origin 'refs/tessera/*:refs/tessera/*'",cwd=q)
    codes(r,"default","full"); print("  ",r.list("default",0)); codes(r,"default","shallow",cwd=q); print("  ",r.list("default",0,cwd=q))
    p=r.t("sync",show=False); print("   sync",[l for l in p.stdout.splitlines() if "move" in l]); codes(r,"default","full after sync"); r.t("sync",show=False,cwd=q); codes(r,"default","shallow after that sync",cwd=q)
for k,f in S.items():
    if not only or k in only: print("######",k,":",f.__doc__,f"[{b}]"); f()
