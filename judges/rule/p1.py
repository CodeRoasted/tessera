import time
from support import foreign_history as fh
from support.foreign_history import *
from support.scopes import *
def test_a(world):
    t=time.time(); s=scopes_fixture(world); print("fixture",time.time()-t); t=time.time()
def test_b(world):
    t=time.time(); s=cited(world,[MOVED]); print("cited",time.time()-t); t=time.time()
    r=world.tessr(s.priv,"check","--json"); print("check",time.time()-t); t=time.time()
    print(r.out[:3000])
    r=world.tessr(s.priv,"fix","--plan"); print("plan",time.time()-t); t=time.time()
    print(r.out,r.err)
    r=world.tessr(s.priv,"fix"); print("fix",time.time()-t); t=time.time()
    print(r.out,r.err)
    print((s.pub/".tessera/registries.toml").read_text())
    print(world.git(s.pub,"log","--stat","--format=%h %s","--all"))
