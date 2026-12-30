"""Every citing line of drawn rewritten works, by what is so and what is said; no limit excused. Copy it into tests/citations, set
SEEDS=2-14 and OUT=<file>, and run it with pytest."""
import os
from collections import Counter
from pathlib import Path
import pytest
from support.meant import OPERATIONS, Skipped, Twins, play
from support.rewritten import desk
from test_check_was_meant import answered, by_place
FIRST,LAST=map(int,os.environ["SEEDS"].split("-"))
@pytest.mark.parametrize("operation", OPERATIONS)
def test_counted(world, operation):
    twins, n, shown = Twins(desk(world)), Counter(), []
    for seed in range(FIRST,LAST):
        try: h = play(twins, seed, operation)
        except Skipped: n["skipped"]+=1; continue
        n["histories"]+=1
        told = answered(twins.here, "--tree", h.tree, *h.told); found=by_place(told)
        for line in twins.lines():
            f=found.get(line.place); right=line.right==line.address
            told_to=f is not None and f[0]=="E-CITE-STALE" and f[1][:1].isupper()
            k=("right" if right else "wrong")+", "+("nothing said" if f is None else ("repair right" if f[1]==line.right else "REPAIR WRONG") if told_to else "asked")
            n[k]+=1
            if k in ("wrong, nothing said",) or "WRONG" in k: shown.append(f"{operation} {seed} {k} {line} {f}"[:300])
    with open(os.environ["OUT"],"a") as out: out.write(f"{operation} {dict(sorted(n.items()))}\n"+"".join(f"   {s}\n" for s in shown))
