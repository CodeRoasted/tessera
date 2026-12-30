"""THE RULE, whole. A version of a list (the rows of one file that cite one page) is SETTLED when each row means what stands at its address.
A version is read against its base: the last settled version before it (several for a merge, or for a work written again, told its old tip).
 1. The version just before is settled, and no cited section moved since: each row means what stands at its address. Settled.
 2. Else the rows expected are those of the base (for several: each side's changes since the fork, added up); the list has the addresses
    they had: stale, `tessr fix` writes the new ones; or the addresses they have now: settled.
    Where the same addresses are also those of another version it knows, with another meaning, it is refused.
 3. Else it is refused, and what follows too, until the author says "it means what stands there" (a confirm line on this list): settled.
A row is (address, title). `to(title)`: its address now, None where it is gone."""
from collections import Counter
SETTLED,STALE,REFUSED="settled","stale","refused"
def expected(bases,fork):
    if len(bases)==1: return list(bases[0])
    n=Counter(fork)
    for b in bases: n.update(Counter(b)); n.subtract(Counter(fork))
    return None if min(n.values(),default=0)<0 else list(n.elements())
def judge(bases,fork,now,to,before=SETTLED):
    """`bases`: rows (address, title) of each settled base; `now`: the addresses of the list; `before`: the verdict of the version just before
    -> (verdict, {address: title} where it is stale)"""
    if before==REFUSED: return REFUSED,None                                          # a question lasts until its answer
    if before==SETTLED and all(to(t)==a for b in bases for a,t in b): return SETTLED,None
    rows=expected(bases,fork)
    if rows is None or any(to(t) is None for _,t in rows): return REFUSED,None
    one=len(bases)==1; now=list(now)
    def read(rows,ordered):
        """What the addresses `now` mean if they are those of `rows`: {address: title}; None where they are not, {} where they say two things."""
        if [a for a,_ in rows]!=now if ordered else sorted(a for a,_ in rows)!=sorted(now): return None
        out={}
        return out if all(out.setdefault(a,t)==t for a,t in rows) else {}
    was,new=read(rows,one),read([(to(t),t) for _,t in rows],one)
    found=[x for x in (was,new,*(() if one else (read(b,True) for b in bases))) if x is not None]
    if was is None and new is None or not all(found) or any(x!=found[0] for x in found): return REFUSED,None    # neither, or two ways to read it
    return (SETTLED,None) if all(to(t)==a for a,t in found[0].items()) else (STALE,found[0])
