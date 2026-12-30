"""One branch, every small history: commits made with or without the hook (a commit is always allowed). A row carries what its author meant.
Wrong in silence: the verdict is settled and a row stands on another section, or stale and the repair puts it on another."""
import sys
from collections import Counter
from settled import *
D=int(sys.argv[1]); ONE="one" in sys.argv
at=lambda page: (lambda t: page.index(t)+1 if t in page else None)
def verdict(base,page,rows,direct): return judge([base],[],[a for a,_ in rows],at(page),direct)
start=("ABC",((1,"A"),(2,"B")),((1,"A"),(2,"B")),0,False,SETTLED); seen={start}; layer=[(start,())]; n=Counter(); bad={}
for d in range(D):
    nxt=[]
    for (page,rows,base,fr,dirty,direct),log in layer:
        out=[]; v,m=verdict(base,page,rows,direct)
        go=lambda p,r,b,f,w,dr=True,di=None: out.append(((p,tuple(r),tuple(b),f,dr,direct if di is None else di),log+(w,)))
        if not(ONE and dirty):  # one change of the page or of the list, then a commit; the repair goes with the change
            if fr<3:
                for p in (0,1): go(page[:p]+"NOP"[fr]+page[p:],rows,base,fr+1,"insert")
            if len(page)>2:
                for p in range(len(page)): go(page[:p]+page[p+1:],rows,base,fr,"take out "+page[p])
            for p in range(len(page)-1): go(page[:p]+page[p+1]+page[p]+page[p+2:],rows,base,fr,"exchange")
            if len(rows)<3:
                for j,t in enumerate(page): go(page,rows+((j+1,t),),base,fr,"add a row "+t)
            for k in range(len(rows)):
                if len(rows)>1: go(page,rows[:k]+rows[k+1:],base,fr,"row out "+rows[k][1])
        if v==STALE: go(page,[(at(page)(m[a]),t) for a,t in rows],base,fr,"fix")
        if v==REFUSED and all(at(page)(t)==a for a,t in rows): go(page,rows,rows,fr,"confirm, commit",False,SETTLED)   # he looks, and says so when it is true
        if dirty:
            b=[(a,page[a-1]) for a,_ in rows] if v==SETTLED and all(a<=len(page) for a,_ in rows) else base
            go(page,rows,b,fr,"commit" if v==SETTLED else "commit past the hook",False,v)
        for s,l in out:
            if s in seen: continue
            seen.add(s); nxt.append((s,l)); page2,rows2,base2,_,_,di2=s; w,m2=verdict(base2,page2,rows2,di2); n["states"]+=1; n[w]+=1
            ok=[at(page2)(t)==a for a,t in rows2]
            if w==REFUSED: n["refused, all right"]+=all(ok); continue
            wrong=not all(ok) if w==SETTLED else any(at(page2)(m2[a])!=at(page2)(t) for a,t in rows2)
            if w==SETTLED and any(a>len(page2) for a,_ in rows2): wrong=False; n["none stands there: another check"]+=1
            if wrong:
                n["WRONG"]+=1; since=l[len(l)-l[::-1].index("commit"):] if "commit" in l else l
                k="a row written or taken out in the same change" if any(x.startswith(("add","row out")) for x in since) else "OTHER"
                n["  "+k]+=1; bad.setdefault((k,w),(l,s))
    layer=nxt
print("one change a commit" if ONE else "any",D,dict(n)); [print("  ",k,*v) for k,v in bad.items()]
