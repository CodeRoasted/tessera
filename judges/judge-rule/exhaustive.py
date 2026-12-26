import sys, itertools, time, random
from multiprocessing import Pool
sys.path[:0]=['/tmp/claude-0/s/575538055764/scratchpad/wt-judge-rule/src','.']
from oracle import proved
from tessr.citations import foreign_history as fh
A='.2'
def sec(t,b): return fh.Section(t,b,t,b,b=='')
def version(doc):
    h=tuple(sec(*s) for s in doc.get(A,[]))
    return fh.Version(h, frozenset(s for a,x in doc.items() if a!=A for s in x))
def product(docs,parents,lines):
    key=[None if d is None else tuple(sorted((a,tuple(s)) for a,s in d.items())) for d in docs]
    vs={k:version(d) for k,d in zip(key,docs) if d and d.get(A)}
    st={(key[p],key[c]) for c,ps in enumerate(parents) for p in ps if key[p]!=key[c] and key[p] in vs and key[c] in vs}
    ls=[fh.Line(l[2],l[3],True,l[2]) if l[0]=='section' else fh.Line(l[1],l[3],False,l[2]) for l in lines]
    return fh.unproved(A,vs,st,ls)
S=[(t,b) for t in 'AB' for b in ('x','y','')]
def docs_of(addrs,dup=False,secs=S):
    opts=[[]]+[[s] for s in secs]
    out=[{a:s for a,s in zip(addrs,c) if s} for c in itertools.product(opts,repeat=len(addrs))]
    if dup: out+=[{A:[S[0],S[4]]},{A:[S[0],S[0]]}]
    return out
SEC=[('section','.9',t,b) for t in 'AB' for b in ('x','y','',None)]
CON=[('confirm',o,n,b) for o,n in ('AB','BA') for b in ('x','y','')]
POOL=SEC+CON
def linesets(k): return [c for n in range(1,k+1) for c in itertools.combinations(POOL,n) if any(l[0]=='section' for l in c)]
def work(job):
    name,first,n,bad,pr=job[0],job[1],0,[],0
    docs,shapes,ls=SETUPS[name]
    for shape in shapes:
        for rest in itertools.product(docs,repeat=len(shape)-1):
            ds=(first,)+rest
            for l in ls:
                a=proved(A,ds,shape,l); b=product(ds,shape,l) is None
                n+=1; pr+=a
                if a!=b and len(bad)<3: bad.append((ds,shape,l,a,b))
    return n,pr,bad
L=lambda n:[()]+[(i,) for i in range(n-1)]
D=[(),(0,),(0,),(1,2)]
D2=[(),(0,),(0,),(2,1)]
small=[(t,b) for t in 'AB' for b in 'xy']
A1=docs_of([A]); 
SETUPS={
 'len2, 3 addresses, <=3 lines':(docs_of([A,'.3','.4'],True),[L(2)],linesets(1)),
 'len2, 2 addresses, <=3 lines':(docs_of([A,'.3'],True),[L(2)],linesets(3)),
 'len3, 2 addresses, <=1 line + pairs':(docs_of([A,'.3'],True),[L(3)],linesets(1)),
 'len4, 1 address, <=2 lines':(docs_of([A],True),[L(4),D],linesets(2)),
 'len5, 1 address, 1 line':(docs_of([A]),[L(5),[(),(0,),(0,),(1,2),(3,)],[(),(0,),(1,),(0,),(2,3)],[(),(0,),(0,),(0,),(1,2,3)]],linesets(1)),
 'len4, 2 addresses, 4 sections, fixed lines':(docs_of([A,'.3'],secs=small),[L(4),D],[(SEC[0],),(SEC[1],CON[0]),(SEC[3],SEC[5])]),
}
if __name__=='__main__':
    for name,(docs,shapes,ls) in SETUPS.items():
        t=time.time()
        with Pool(4) as p: r=p.map(work,[(name,d) for d in docs],1)
        bad=[b for x in r for b in x[2]]
        print(f"{name}: {len(docs)}^k docs, {len(shapes)} graphs, {len(ls)} line sets: {sum(x[0] for x in r):,} histories, {sum(x[1] for x in r):,} proved, {len(bad)} differ, {time.time()-t:.0f} s",flush=True)
        for b in sorted(bad,key=str)[:4]: print('   ',b)
