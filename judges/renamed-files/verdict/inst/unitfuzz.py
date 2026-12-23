"""Held.document / unchanged / the Ledger's order against model.py, in process, on drawn baselines and records: no repository."""
import sys,random,time,re,hashlib
B=sys.argv[1]; seed=int(sys.argv[2]); secs=float(sys.argv[3]); sys.path[:0]=[B+"/src","/home/user/lab/verdict2/inst"]
import model as m
from tessr.citations import held as H
from types import SimpleNamespace as NS
class G:
    def object_oid(s,k,d): return hashlib.sha1(b"blob %d\0"%len(d)+d).hexdigest()
g=G(); D=random.Random(seed); t0=time.time(); n=k=0; got={"number":0,"text":0,"place":0,None:0}
TX=[b"# A\n\nx\n",b"# A\r\n\r\nx\r\n",b"# A\n\nx\n\n\n",b"# B\n\ny\n",b"# B\n\ny",b"# C\n\nz  \n",b"# C\n\nz\n",b"# A\n\nX\n"]
NM=["a.md","b.md","sub/c.md","NOTE-1.md","NOTE-2.md","sub/NOTE-1.md","NOTE-3.md","z.md"]
num=lambda p:int(x[1]) if (x:=re.fullmatch(r"(?:.*/)?NOTE-(\d+)\.md",p)) else None
def held(docs):
    h=object.__new__(H.Held); d=h.__dict__
    texts=[(p,H.Text.of(g,t)) for p,t in docs]; found={}
    for p,_ in docs:
        if num(p): found.setdefault(num(p),[]).append(p)
    for a,v in {"texts":texts,"stated":{q:l[0] for q,l in found.items() if len(l)==1},"files":{p:g.object_oid("blob",t) for p,t in docs},"rows":[]}.items(): 
        d[a]=v
    return h
while time.time()-t0<secs:
    docs=[(p,D.choice(TX)) for p in sorted(D.sample(NM,D.randint(0,6)))]
    h=held(docs); md=[m.Doc(p,t,1,num(p)) for p,t in docs]
    for _ in range(20):
        no=D.choice([None,1,2,3,4]); rec=[(D.choice(NM+["gone.md"]),m.oid(D.choice(TX+[b"other"]))) for _ in range(D.randint(0,4))]
        a=h.document(no,rec); f=m.find_old(md,no,[m.Record(*x) for x in rec]); b=f.doc.place if f else None
        assert a==b,("document",docs,no,rec,a,b); got[f.why if f else None]+=1; n+=1
        t=D.choice(TX+[b"# C\n\nz\n \t\n",b"q"]); assert h.unchanged(t)==(m.canon(t) in {m.canon(x) for _,x in docs}),("unchanged",docs,t)
        # a record added after never changes a document found
        if a is not None: assert h.document(no,rec+[(D.choice(NM),m.oid(D.choice(TX)))])==a
    # the order of the Ledger's commits, and the continuation of a kept head
    N=D.randint(1,14); ids=[f"{D.getrandbits(40):010x}" for _ in range(N)]; par={}
    for i,c in enumerate(ids): par[c]=tuple(D.sample(ids[:i],min(i,D.choice([1,1,1,2])))) if i and D.random()<.93 else ()
    up=set(); st=[ids[-1]]
    while st:
        c=st.pop()
        if c not in up: up.add(c); st+=par[c]
    H._parents=lambda git,head,cs:{c:par[c] for c in cs}
    depth={}
    for c in ids: depth[c]=1+max((depth[p] for p in par[c]),default=0)
    want=sorted(up,key=lambda c:(depth[c],c)); kept=D.choice([None]+ids)
    o,cont=H._in_order(g,NS(commit=ids[-1]),kept)
    if cont:
        i=want.index(kept); assert o==want[i+1:],("continued",par,kept,o,want)
    else: assert o==want,("order",par,o,want)
    k+=1
print(f"{n} lookups {got}, {k} ledgers, seed {seed}, {time.time()-t0:.0f} s: no difference")
