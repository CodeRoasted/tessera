"""Small pending changes: rule S0 (state alone), rule S1 (tessr fix writes what it moved in the moves file, as renumber does)."""
import sys
from collections import Counter
D=int(sys.argv[1]); RULE=sys.argv[2]; ONE="one" in sys.argv; SHOW=int(sys.argv[-1]) if sys.argv[-1].isdigit() and len(sys.argv)>3 else 12
A="?"
def tgt(t,a,page):
    at=[i+1 for i,x in enumerate(page) if x==t]
    return at[0] if len(at)==1 else None
from core import read as core_read, ASK
def read(N,rec,page,M):
    to=lambda t,a: tgt(t,a,page)
    v=core_read([list(N)],[],to,M)
    if v is None: return "now"
    if v==ASK: return A
    out=[]
    for a in M:
        x=to(v[a],a); out.append("ok" if x==a else "gone" if x is None else x)
    return "now" if all(x=="ok" for x in out) else out
start=("ABC",((1,"A"),(2,"B")),((1,"A"),(2,"B")),None,0,())
seen={start[:4]}; layer=[start]; n=Counter(); bad={}
for d in range(D):
    nxt=[]
    for items,rows,head,rec,fr,log in layer:
        out=[]; page=list(items); M=[a for a,_ in rows]
        def add(i,r,h,c,f,w): out.append((i,tuple(r),h,c,f,log+(w,)))
        v=read(head,rec,page,M); since=log[len(log)-log[::-1].index("commit"):] if "commit" in log else log
        content=[w for w in since if w not in("fix",)]
        if not (ONE and content):
            new="NOPQ"[fr] if fr<4 else None
            if new:
                for p in (0,1): add(items[:p]+new+items[p:],rows,head,rec,fr+1,f"insert {new} at {p+1}")
            if len(items)>2:
                for p in range(len(items)): add(items[:p]+items[p+1:],rows,head,rec,fr,f"take out {items[p]}")
            for p in range(len(items)-1): add(items[:p]+items[p+1]+items[p]+items[p+2:],rows,head,rec,fr,f"exchange {items[p]},{items[p+1]}")
            if len(rows)<3:
                for j,t in enumerate(items): add(items,rows+((j+1,t),),head,rec,fr,f"add a row for {t}")
            for k in range(len(rows)):
                if len(rows)>1: add(items,rows[:k]+rows[k+1:],head,rec,fr,f"take the row of {rows[k][1]} out")
        if isinstance(v,list) and "gone" not in v and any(isinstance(x,int) for x in v):
            to=[x if isinstance(x,int) else a for x,a in zip(v,M)]; last=rec if rec is not None else head
            add(items,[(a,t) for a,(_,t) in zip(to,rows)],head,tuple((a,t) for a,(_,t) in zip(to,last)) if RULE=="S1" else rec,fr,"fix")
        if v=="now" and all(a<=len(page) for a in M): add(items,rows,tuple((a,page[a-1]) for a in M),None,fr,"commit")
        for s in out:
            if s[:4] in seen: continue
            seen.add(s[:4]); nxt.append(s); i,r,h,c=s[:4]; m=[a for a,_ in r]; w=read(h,c,list(i),m); n["states"]+=1
            wrong=[x for x in r if i.find(x[1])+1!=x[0]]
            if w==A: n["asked"]+=1; n["asked, all right"]+=not wrong; continue
            sil=wrong if w=="now" else [x for x,y in zip(r,w) if (y=="ok" and i.find(x[1])+1!=x[0]) or (isinstance(y,int) and i.find(x[1])+1!=y)]
            sil=[x for x in sil if x[0]<=len(i)]
            if sil:
                n["wrong"]+=1; L=s[5]; L=L[len(L)-L[::-1].index("commit"):] if "commit" in L else L
                writ=any(x.startswith("add a row") and any(y.split()[0] in("insert","exchange") or y.startswith("take out") for y in L[k+1:]) for k,x in enumerate(L))
                n["wrong, a row written then an item moved"]+=writ
                if not writ: bad.setdefault((len(L),tuple(" ".join(x.split()[:2]) for x in L)),s)
    layer=nxt
print(RULE,"one change by commit" if ONE else "",D,dict(n))
for k,s in sorted(bad.items())[:SHOW]: print("  ",s[5],"->",s[0],s[1],"HEAD",s[2],"rec",s[3])
