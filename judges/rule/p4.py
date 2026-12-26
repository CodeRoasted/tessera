import random,time
import pytest
from support import foreign_rule as rule, foreign_history as fh
from support.foreign_history import *
def test_time(world):
    rng=random.Random(1); par=rule.graph(rng,9); print(par)
    h={f"@-{n}":rule.drawn(rng,par,Section(2,"First","Some words.")) for n in range(3,303)}
    t=time.time(); s=fh.many(world,par,h); print("build",time.time()-t)
    for a in (("check",),("fix","--plan"),("fix",)):
        t=time.time(); r=world.tessr(s.priv,*a); print(a,time.time()-t, r.out.splitlines()[-8:])
    from collections import Counter; print(Counter(str(rule.unproved(x)) for x in h.values()))
    for q in range(1,7): print(rule.graph(random.Random(q),9))
