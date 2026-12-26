"""random repos (links, modes, submodules, merges, nested folders swapped with files): _linked and states against ls-tree / diff-tree -r"""
import random,sys,subprocess,tempfile,collections,time,os,shutil
from pathlib import Path
from collections import Counter
from tessr.citations import foreign_history as F
from tessr.foundation.gitio import Git
def sh(d,*a,i=None): return subprocess.run(["git","-C",d,*a],input=i,capture_output=True,check=True).stdout
NAMES=["a","b","a.md","b.md","a-b","a.b","A","é","x y","[q]*","a\tb","#1"]
def paths(rng): return "/".join(rng.choice(NAMES) for _ in range(rng.choice((1,1,2,2,3,4))))
def fits(t,p): return not any(q.startswith(p+"/") or p.startswith(q+"/") for q in t)
def mutate(rng,t,blobs):
    t=dict(t)
    for _ in range(rng.choice((0,1,1,2,4))):
        r=rng.random()
        if r<.35 and t:
            p=rng.choice(sorted(t)); v=t.pop(p); q=paths(rng)
            if fits(t,q): t[q]=v
        elif r<.5 and t:   # move a folder
            fs=sorted({p[:i] for p in t for i,c in enumerate(p) if c=="/"})
            if fs:
                f=rng.choice(fs); q=paths(rng); mv={p:t.pop(p) for p in list(t) if p.startswith(f+"/")}
                for p,v in mv.items():
                    n=q+p[len(f):]
                    if fits(t,n): t[n]=v
        elif r<.7:
            q=paths(rng)
            if fits(t,q): t[q]=(rng.choice(("100644","100644","100644","100755","120000","160000")),rng.choice(blobs))
        elif r<.8 and t: t.pop(rng.choice(sorted(t)))
        elif t:
            p=rng.choice(sorted(t)); t[p]=(rng.choice(("100644","100755","120000","160000",t[p][0])),rng.choice((t[p][1],rng.choice(blobs))))
    return t
def one(seed,fmt):
    rng=random.Random(seed); d=tempfile.mkdtemp(dir=os.environ["FZ"])
    try:
        sh(d,"init","-q","--bare",f"--object-format={fmt}")
        blobs=[sh(d,"hash-object","-w","--stdin",i=(b"t%d"%k if k else b"")).decode().strip() for k in range(4)]
        n=rng.randrange(3,14); trees=[]; par=[]; s=[]
        for i in range(n):
            if i==0 or rng.random()<.05: ps=[]
            else: ps=rng.sample(range(i),min(i,rng.choice((1,1,1,2,2,3)))); 
            if ps and i-1 not in ps and rng.random()<.7: ps[0]=i-1; ps=list(dict.fromkeys(ps))
            base=trees[rng.choice(ps)] if ps else {}
            t=mutate(rng,base,blobs) if ps else mutate(rng,mutate(rng,mutate(rng,{},blobs),blobs),blobs)
            if len(ps)>1 and rng.random()<.5:
                for p,v in trees[ps[-1]].items():
                    if fits(t,p) : t[p]=v
            trees.append(t); par.append(ps)
        used={p for q in par for p in q}; heads=[i for i in range(n) if i not in used]
        if len(heads)>1: trees.append(dict(trees[heads[0]])); par.append(heads); n+=1
        ids=[]
        for t,ps in zip(trees,par):
            idx=os.path.join(d,"idx"); 
            if os.path.exists(idx): os.remove(idx)
            env={**os.environ,"GIT_INDEX_FILE":idx,"GIT_AUTHOR_NAME":"t","GIT_AUTHOR_EMAIL":"t","GIT_COMMITTER_NAME":"t","GIT_COMMITTER_EMAIL":"t"}
            subprocess.run(["git","-C",d,"update-index","-z","--index-info"],input="".join(f"{m} {o}\t{p}\0" for p,(m,o) in t.items()).encode(),env=env,check=True)
            tr=subprocess.run(["git","-C",d,"write-tree","--missing-ok"],env=env,capture_output=True,check=True).stdout.decode().strip()
            c=subprocess.run(["git","-C",d,"commit-tree",tr,*[x for p in ps for x in("-p",ids[p])]],input=f"{len(ids)}".encode(),env=env,capture_output=True,check=True).stdout.decode().strip(); ids.append(c)
        allp=sorted({p for t in trees for p in t})
        want=set()
        for p in rng.sample(allp,min(len(allp),rng.choice((1,2,4)))):
            if all(not p.startswith(q+"/") and not q.startswith(p+"/") for q in want): want.add(p)
        if not want: return 0,"none"
        # oracle by diff-tree -r
        link=collections.defaultdict(set)
        for i,ps in enumerate(par):
            for p in ps:
                g,c=collections.defaultdict(set),collections.defaultdict(set)
                f=sh(d,"diff-tree","-r","-z","--raw","--no-renames","--no-abbrev",ids[p],ids[i]).split(b"\0")
                for m,q in zip(f[::2],f[1::2]):
                    a,b,x,y,_=m[1:].decode().split(); q=q.decode("utf-8","surrogateescape")
                    A,B=a.startswith("100"),b.startswith("100")
                    if A and not B: g[x].add(q)
                    if B and not A: c[y].add(q)
                for o in g.keys()&c.keys():
                    s={*g[o],*c[o]}
                    for x in s: link[x]|=s
        seen=set(want); todo=list(want); comp={}
        def close(p):
            s={p}; td=[p]
            while td:
                for y in link[td.pop()]-s: s.add(y); td.append(y)
            return s
        exp={p:close(p) for p in want}
        h=object.__new__(F._History); h.path=Path(d); h.git=Git(Path(d)); h.over=lambda:None; h.kept=Counter(); h.paths=[F.REGISTRIES_FILE]; h.states={}; h.steps={}; h.tip=ids[-1]
        big=any(x.startswith(y+"/") for x in set().union(*exp.values()) for y in set().union(*exp.values()))
        try:
            h._walk(set(want)); got=h._linked(set(want))
        except F._Unread as u:
            return (1 if not big else 0),f"refused {u} big={big}"
        res={p:got.get(p,{p}) for p in want}
        bad=[(p,res[p]^exp[p]) for p in want if res[p]!=exp[p]]
        for i,c in enumerate(ids):
            if c in h.states:
                for q,o in zip(h.paths[1:],h.states[c][1:]):
                    e=trees[i].get(q); e=e[1] if e and e[0].startswith("100") else None
                    if e!=o: bad.append(("state",i,q,o,e))
        if len(h.states)!=len(ids): bad.append(("commits",len(h.states),len(ids)))
        if big: bad.append("under another, not refused")
        return len(bad),bad or ("linked" if any(len(v)>1 for v in exp.values()) else "alone")
    finally: shutil.rmtree(d)
a,b=map(int,sys.argv[1:3]); t=time.time(); c=Counter(); nb=0
for s in range(a,b):
    if time.time()-t>float(sys.argv[3]): break
    n,w=one(s,"sha256" if s%5==0 else "sha1")
    if n: nb+=1; print("BAD",s,w,flush=True) if nb<8 else None
    c[w if isinstance(w,str) else "bad"]+=1
print(s-a+1,"repos",dict(c),"bad",nb,round(time.time()-t))
