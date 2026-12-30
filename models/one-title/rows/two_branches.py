"""Two branches, each a few settled commits of one change each with its repair, joined by git's own merge of lines; the rows are bare
addresses, the worst case. `merge`: one merge, or a squash, which gives the judge the same three versions. `rebase`: every path of the
second branch is replayed commit by commit on the first, and the last commit alone is judged, told the tip the work had."""
import sys,subprocess,tempfile,os
from collections import Counter
from functools import lru_cache
D1,D2=int(sys.argv[1]),int(sys.argv[2]); HOW=sys.argv[3]; SHOW=int(sys.argv[-1])
tmp=tempfile.mkdtemp(dir=os.environ.get("TMPDIR","/tmp"))
@lru_cache(None)
def join(o,a,b):
    if a==o: return b
    if b==o or a==b: return a
    ps=[]
    for n,x in zip("oab",(o,a,b)):
        p=f"{tmp}/{n}"; open(p,"w").write("".join(f"{y}\n" for y in x)); ps.append(p)
    r=subprocess.run(["git","merge-file","-p",ps[1],ps[0],ps[2]],capture_output=True,text=True)
    return None if r.returncode else tuple(r.stdout.split())
def tgt(t,page):
    at=[i+1 for i,x in enumerate(page) if x==t]; return at[0] if len(at)==1 else None
from settled import *
def rule(base,p1,p2,page,M):
    def rows(s): return [(a,s[0][a-1]) for a in s[1]]
    v,m=judge([rows(p1),rows(p2)],rows(base),M,lambda t: tgt(t,page))
    return "now" if v==SETTLED else "ask" if v==REFUSED else m
after={}
def side(start,depth,letters):
    """every state a branch can reach: page, rows (uid, address, item)"""
    seen={start:()}; layer=[start]
    for _ in range(depth):
        nxt=[]
        for pg,rows in layer:
            log=seen[(pg,rows)]; out=[]
            def settle(p,r,w):
                ok=[(u,p.index(t)+1,t) for u,a,t in r if t in p]   # one change, its repair, each question answered: a row of an item taken out goes with it
                out.append(((p,tuple(ok)),w))
            free=[x for x in letters if not any(x in w for w in log)]
            if free:
                for k in (0,1): settle(pg[:k]+(free[0],)+pg[k:],rows,f"insert {free[0]} at {k+1}")
                for t in pg: out.append(((pg,rows+((letters+str(len(log)),pg.index(t)+1,t),)),f"add a row for {t}"))
            if len(pg)>2:
                for t in pg: settle(tuple(x for x in pg if x!=t),rows,f"take out {t}")
            for k in range(len(pg)-1): settle(pg[:k]+(pg[k+1],pg[k])+pg[k+2:],rows,f"exchange {pg[k]},{pg[k+1]}")
            if len(rows)>1:
                for r in rows: out.append(((pg,tuple(x for x in rows if x!=r)),f"take the row of {r[2]} out"))
            for s,w in out:
                if s not in seen: seen[s]=log+(w,); nxt.append(s)
                after.setdefault((pg,rows),{})[s]=w
        layer=nxt
    return seen
base=(tuple("ABC"),(("0",1,"A"),("1",2,"B")))
L=side(base,D1,"NOP"); after.clear(); R=side(base,D2,"XYZ")  # each branch its own moves: a number given to a row is of one branch
n=Counter(); bad=[]
addr=lambda r: tuple(str(a) for _,a,_ in r)
def paths(depth):
    """every path of the second branch, not the shortest alone"""
    out=[(base,)]; layer=out
    for _ in range(depth): layer=[p+(s,) for p in layer for s in after.get(p[-1],()) if s not in p]; out=out+layer
    return out[1:]
def replay(pa,ra,path):
    """the page and the rows that git leaves, None where it stops"""
    page,rows=pa,addr(ra)
    for old,new in zip(path,path[1:]):
        if page is not None: page=join(old[0],page,new[0])
        if rows is not None: rows=join(addr(old[1]),rows,addr(new[1]))
    return page,rows
if HOW=="rebase": work=[(p[-1],tuple(after[a][b] for a,b in zip(p,p[1:])),p) for p in paths(D2)]
else: work=[(s,l,(base,s)) for s,l in R.items()]
for (pa,ra),la in L.items():
    for (pb,rb),lb,path in work:
        page,got=replay(pa,ra,path)
        if page is None: n["the document itself conflicts: a person writes it"]+=1; continue
        if len(set(page))<len(page): continue
        n["merges"]+=1
        ub={u:(a,t) for u,a,t in base[1]}; ua={u:(a,t) for u,a,t in ra}; ur={u:(a,t) for u,a,t in rb}
        truth={}
        for u in {*ub,*ua,*ur}:
            if u in ub and (u not in ua or u not in ur): continue
            truth[u]=(ua[u] if u in ua and (u not in ub or ua[u]!=ub[u]) else ur[u] if u in ur else ua[u])
        want=Counter(truth.values())   # the rows as the two sides left them, each with the item meant
        picks={"git":got} if got is not None else {"ours":addr(ra),"theirs":addr(rb)}
        if got is None: n["conflicts"]+=1
        for how,rows in picks.items():
            M=[int(x) for x in rows]; v=rule((base[0],[a for _,a,_ in base[1]]),(pa,[a for _,a,_ in ra]),(pb,[a for _,a,_ in rb]),page,M)
            meant=want if how=="git" else Counter((a,t) for _,a,t in (ra if how=="ours" else rb))
            holds=lambda a: page[a-1] if a<=len(page) else None
            if Counter(M)!=Counter(a for a,t in meant.elements()):
                ok=v=="now" and {holds(a) for a in M}=={t for a,t in meant.elements()} or isinstance(v,dict) and {v[a] for a in M}=={t for a,t in meant.elements()}
                n[how,"git gave other rows than the two sides left", "asked" if v=="ask" else "one row for each item meant" if ok else "a row lost or doubled, each on a section its side meant" if all((v[a] if isinstance(v,dict) else holds(a)) in {t for r in (ra,rb) for _,_,t in r} for a in M) else "WRONG"]+=1
                if v!="ask" and not ok: bad.append((len(la)+len(lb),"other rows",how,la,lb,page,M,dict(meant),v)) 
                continue
            wrong=[(a,t) for a,t in meant.elements() if holds(a)!=t and t in page]
            if v=="ask": n[how,"asked","all right" if not wrong else "some wrong"]+=1; continue
            if v=="now": n[how,"silent","WRONG" if wrong else "right"]+=1; w=bool(wrong)
            else:
                w=any(v[a]!=t for a,t in meant); st=any(tgt(t,page)!=a for a,t in v.items())
                n[how,"repair" if st else "silent","WRONG" if w else "right"]+=1
            if w: bad.append((0,"NAMED",how,la,lb,page,M,dict(meant),v))
print(HOW,D1,D2)
for k,v in sorted(n.items(),key=str): print("  ",v,k)
for b in sorted(bad,key=lambda b:b[0])[:SHOW]: print("  ",*b[1:])
