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
    """The rows of one base; of several, each side's changes since the fork added up, a change that they all made alike counted
    for each of them, or once: the file shows which."""
    if len(bases)==1: return [list(bases[0])]
    f=Counter(fork); sides=[Counter(b) for b in bases]; out=[]
    for alike in (sum,lambda d: d[0]):
        n={}
        for row in {row for c in (f,*sides) for row in c}:
            d=[c[row]-f[row] for c in sides if c[row]!=f[row]]
            n[row]=f[row]+((alike if len(d)==len(sides) and len(set(d))==1 else sum)(d) if d else 0)
        if min(n.values(),default=0)>=0 and (rows:=[row for row in sorted(n) for _ in range(n[row])]) not in out: out.append(rows)
    return out
def judge(bases,fork,now,to,before=SETTLED,earlier=()):
    """`bases`: rows (address, title) of each settled base; `now`: the addresses of the list; `before`: the verdict of the version just before;
    `earlier`: in a work that git wrote again, the rows of every version that it had
    -> (verdict, {address: title} where it is stale)"""
    if before==REFUSED: return REFUSED,None                                          # a question lasts until its answer
    if before==SETTLED and all(to(t)==a for b in bases for a,t in b):
        # nobody wrote what git takes out: a row that an earlier version of the work held, with another meaning, came back
        back={a for a,t in earlier if to(t)!=a}
        came=[Counter(now)-Counter(a for a,_ in rows) for rows in expected(bases,fork) or [()]]
        return (REFUSED if back and all(back&set(c) for c in came) else SETTLED),None
    ways=[rows for rows in expected(bases,fork) if all(to(t) is not None for _,t in rows)]
    one=len(bases)==1; now=list(now)
    def read(rows,ordered):
        """What the addresses `now` mean if they are those of `rows`: {address: title}; None where they are not, {} where they say two things."""
        if [a for a,_ in rows]!=now if ordered else sorted(a for a,_ in rows)!=sorted(now): return None
        out={}
        return out if all(out.setdefault(a,t)==t for a,t in rows) else {}
    held=[x for rows in ways for x in (read(rows,one),read([(to(t),t) for _,t in rows],one)) if x is not None]
    found=held+[x for b in bases if not one and (x:=read(b,True)) is not None]
    if not held or not all(found) or any(x!=found[0] for x in found): return REFUSED,None    # neither, or two ways to read it
    return (SETTLED,None) if all(to(t)==a for a,t in found[0].items()) else (STALE,found[0])
