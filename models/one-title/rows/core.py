"""The one rule. A row is (address, title meant). `to(title, address)`: where the section is now, None where it is gone.
Answers: per address the title its rows mean, or ASK."""
from collections import Counter
ASK="ask"
def reading(rows,to,M,ordered=True):
    """What the addresses `M` are, read as `rows` moved: as they were, or as tessr fix writes them, the rows whose section is gone there or
    taken out. A dict address -> title; None where M is neither; ASK where it is both with two meanings, or two rows of the same bytes differ."""
    here=lambda x: list(x) if ordered else sorted(x)
    left=[r for r in rows if to(r[1],r[0]) is not None]; found=[]
    for some in ([rows,left] if len(left)<len(rows) else [rows]):
        for moved in (False,True):
            if moved and len(some)>len(left): continue
            at=[(to(t,a) if moved else a,t) for a,t in some]
            if here(a for a,_ in at)!=here(M): continue
            per={}
            for a,t in at: per.setdefault(a,set()).add(t)
            if any(len(x)>1 for x in per.values()): return ASK
            found.append({a:next(iter(x)) for a,x in per.items()})
    if not found: return None
    return found[0] if all(x==found[0] for x in found) else ASK
def read(parents,base,to,M):
    """`parents`: the rows of each version before (one: a change or a commit; several: a merge, or a work written again told its old tip),
    `base`: the rows where they parted. None: every row means what its address holds now, its author wrote it so."""
    if all(to(t,a)==a for rows in parents for a,t in rows): return None
    if len(parents)==1:
        got=reading(parents[0],to,M); return ASK if got is None else got
    total=Counter(base); merged=Counter()
    counts=[Counter(rows) for rows in parents]
    for k in {k for c in (total,*counts) for k in c}: merged[k]=total[k]+sum(c[k]-total[k] for c in counts)
    says={}
    for (a,t),n in merged.items():
        if n>0: says.setdefault(a,set()).add(t)
    torn=min(merged.values(),default=0)<0
    found=[] if torn else [reading(list(merged.elements()),to,M,ordered=False)]
    for rows in parents:
        got=reading(rows,to,M)
        if isinstance(got,dict) and (torn or any(says.get(a,{t})!={t} for a,t in got.items())): got=ASK
        found.append(got)
    found=[x for x in found if x is not None]
    return found[0] if found and all(x==found[0] and x!=ASK for x in found) else ASK
