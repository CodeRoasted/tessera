"""Finding 6: a line citing outside `cited_from`, written at every commit of a history, B and S at every place."""
from lib import *
import random,time,collections
from scoped import CFG
seed=int(sys.argv[1]);N=int(sys.argv[2]);b=sys.argv[3] if len(sys.argv)>3 else "build"
base=CFG.split("[registries.req]")[0]
st=collections.Counter();bad=[];t0=time.time()
for s in range(seed,seed+N):
    if time.time()-t0>280: print("stopped",s);break
    rng=random.Random(s); K=rng.choice([4,5,6]); Bi=rng.randrange(1,K-1); tight=rng.randrange(Bi,K)
    F={".tessera/registries.toml":base,"docs/dec/DEC-1.md":"# DEC-1 A\n\n## 1. F\n\nx\n","docs/dec/DEC-2.md":"# DEC-2 B\n","n.md":"n\n"}
    r=fresh("hor",F,b); r.t("setup","converge",ok=True); r.land(); commits=[]; intro={}; cfg=base; L=["n"]
    for i in range(K):
        if i==Bi or i==tight:
            cfg=base+'\n[registries.dec.shape]\nenforce = "new"\n'+('max_lines = 400\n' if i<tight else 'cited_from = ["dec"]\n')
        r.w(".tessera/registries.toml",cfg)
        if rng.random()<.85:
            line=f"line {i} DEC-1{rng.choice(['','.1'])}"; L.insert(rng.randrange(len(L)+1),line); intro[line]=i
        r.w("n.md","\n".join(L)+"\n"); r.w("o.txt",str(i)); commits.append(r.land())
    S=rng.choice([None]+list(range(K)))
    if S is not None: cfg+=f'\n[horizon]\nstart = "{commits[S]}"\n'; r.w(".tessera/registries.toml",cfg); r.w("o.txt","h"); r.land()
    late=rng.random()<.5
    if late: L.insert(rng.randrange(len(L)+1),"late DEC-1"); r.w("n.md","\n".join(L)+"\n"); r.land()
    wt=rng.random()<.5
    if wt: L.insert(rng.randrange(len(L)+1),"tree DEC-1"); r.w("n.md","\n".join(L)+"\n")
    # B is the first parent of the commit that set enforce=new (UG: ADR-21.2); S stands for it when S is after B
    basei=Bi-1; 
    if S is not None and S>basei: basei=S
    want=sorted(i+1 for i,l in enumerate(L) if "DEC-1" in l and not (l in intro and intro[l]<=basei))
    d=r.check(); d.f+=[(e["code"],e["location"]) for e in d.j.get("unfinished",[]) or []]; got=sorted(int(x[1].split(":")[1]) for x in d.f if x[0]=="E-CITE-FROM"); other=[x for x in d.f if x[0]!="E-CITE-FROM"]
    j=d.j.get("baselines"); bc=commits[basei] if basei>=0 else None
    stt=r.t("status"); m=re.search(r"(\d+) (?:citations?)[^\n]*",stt.t); g=len([l for l in L if l in intro and intro[l]<=basei])
    jj=json.dumps(j); okb= bc is None or bc in jj
    st["ok" if got==want and not other else "BAD"]+=1; st["baseline named" if okb else "BASELINE NOT NAMED"]+=1
    st["refused lines"]+=len(want); st["grandfathered"]+=g
    gl=[l for l in stt.t.splitlines() if "grandfather" in l]
    if s<seed+3: print("status:",gl,g)
    n=re.findall(r"(\d+) grandfathered citation",stt.t); st["status count ok" if (not g and not n) or (n and int(n[0])==g) else "STATUS COUNT"]+=1
    if not((not g and not n) or (n and int(n[0])==g)): bad.append((s,"status",g,n,gl,want))
    if os.environ.get("KEEP"): print(r.p)
    if got!=want or other or not okb: bad.append((s,"K",K,"B",Bi,"tight",tight,"S",S,"late",late,"wt",wt,"want",want,"got",got,other[:2],L,jj[:200]))
print(st);[print(x) for x in bad[:12]]
