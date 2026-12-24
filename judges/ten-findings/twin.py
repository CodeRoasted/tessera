"""Generated histories judged by main and by the build: every difference is listed by class; red-from-green apart."""
from lib import *
import random,collections,time
seed=int(sys.argv[1]);N=int(sys.argv[2])
def conf(rng,enf):
    pol=lambda: rng.choice(['','cite_policy = "strict"\n'])
    syn=rng.choice(['{label}. ','{label}. ','{id}.{label} — ','{PREFIX}-{n:03}.{label} — ','§{label} '])
    dec=f'''[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1
{pol()}[registries.dec.storage]
kind = "directory"
path = "docs/dec"
{rng.choice(['','file_name = "{PREFIX}-{n:03}.md"'])}
[registries.dec.document]
kind = "markdown"
[[registries.dec.document.labels]]
on = "heading"
shape = "number"
syntax = "{syn}"
{rng.choice(['','required = true'])}
'''
    jobs=f'''[registries.jobs]
prefix = "JOB"
title = "Jobs"
counter_start = 1
{pol()}[registries.jobs.storage]
kind = "directory"
path = "docs/jobs"
'''
    shape=f'''[registries.jobs.shape]
enforce = "{enf}"
[[registries.jobs.shape.fields]]
name = "After"
value = "{rng.choice(['addresses','addresses','text'])}"
cites = {rng.choice(['["jobs"]','["jobs", "dec"]'])}
'''
    cf='[registries.dec.shape]\nenforce = "new"\ncited_from = ["jobs"]\n'
    head='schema = 15\n\n[project]\nname = "landed"\nscope = "priv"\n\n[allocator]\nremote = "origin"\n\n'+('[policy]\nadopt_on_commit = true\n\n' if rng.random()<.4 else '')
    return head,dec,jobs,shape,cf,syn
def lab(syn,n,k): return syn.replace("{id}",f"DEC-{n}").replace("{PREFIX}","DEC").replace("{n:03}","%03d"%n).replace("{label}",str(k))
def tok(rng):
    p=rng.choice(["DEC","JOB"]); return rng.choice(["","","priv::"])+f"{p}-{rng.choice(['','','','0','00'])}{rng.choice([1,1,2,2,3,9])}{rng.choice(['','','.1','.2','.4'])}"
def doc(rng,syn,n):
    out=f"# DEC-{n} T{n}\n"
    for k in rng.sample([1,2,3,4],rng.choice([1,2,3])):
        l=lab(syn,n,k) if rng.random()<.93 else rng.choice(["",lab(syn,n,1)])
        t=rng.choice(["Alpha","Beta","Gamma"])+rng.choice([""," [x](http://a.example)"," [y](a.md)"," `[z](q)`"," ![i](http://i.example)"," [a][r]"," <http://u.example>"])
        out+=f"\n## {l}{t} {k}{n}\n\nBody {k} {rng.choice(['one','two'])}. {tok(rng) if rng.random()<.3 else ''}\n"
    return out+"\n[r]: http://r.example\n"
def job(rng,n):
    v=", ".join(tok(rng) for _ in range(rng.choice([1,1,2,3])))
    v=rng.choice([v]*6+[v+".",v+" and",v.replace(", ",","),"", "none"])
    return f"# JOB-{n} J\n\n**After:** {v}\n\n{tok(rng)}\n"
dname=lambda c,n: f"docs/dec/DEC-{n:03}.md" if "{PREFIX}-{n:03}.md" in c else f"docs/dec/DEC-{n}.md"
st=collections.Counter(); ex=collections.defaultdict(list); t0=time.time()
for s in range(seed,seed+N):
    if time.time()-t0>290: print("stopped before",s); break
    rng=random.Random(s); head,dec,jobs,shape,cf,syn=conf(rng,rng.choice(["new","all"]))
    if "{n:03}.{label}" in syn: dec=dec.replace("\n\n[registries.dec.document]",'\n[registries.dec.document]')
    c0=head+dec+jobs; clean=lambda n:f"# DEC-{n} T{n}\n\n## {lab(syn,n,1)}First\n\nA.\n\n## {lab(syn,n,2)}Second\n\nB.\n"
    r=fresh(f"twin",{".tessera/registries.toml":c0,dname(dec,1):clean(1),dname(dec,2):clean(2),"docs/jobs/JOB-1.md":"# JOB-1 J\n\n**After:** JOB-2\n","docs/jobs/JOB-2.md":"# JOB-2 J\n\n**After:** JOB-1\n","docs/dec/a.txt":"x","n.md":"See DEC-1.1 and priv::DEC-2.\n","a.md":"a\n"},"main")
    d=r.t("setup","converge")
    if d.code: st["setup fails"]+=1; ex["setup"].append((s,d.t[:200])); continue
    r.land(); cfg=c0; comm=[]
    for step in range(rng.choice([2,3,4,5])):
        k=rng.random()
        if k<.35: n=rng.choice([1,2]); r.w(dname(dec,n),doc(rng,syn,n))
        elif k<.55: r.w(f"docs/jobs/JOB-{rng.choice([1,2])}.md",job(rng,1))
        elif k<.75: r.w("n.md",r.r("n.md").decode()+f"{rng.random():.3f} {tok(rng)} {tok(rng)}\n")
        elif k<.85 and shape not in cfg: cfg+=shape
        elif k<.95 and cf not in cfg: cfg+=cf
        elif comm and "[horizon]" not in cfg: cfg+=f'\n[horizon]\nstart = "{rng.choice(comm)}"\n'
        r.w(".tessera/registries.toml",cfg); comm.append(r.land())
    if rng.random()<.6: r.w("n.md",r.r("n.md").decode()+f"new {tok(rng)}\n")
    if rng.random()<.3: r.w(dname(dec,1),doc(rng,syn,1))
    if rng.random()<.3: r.w(dname(dec,rng.choice([2,5,6])),doc(rng,syn,5))
    q=r.copy("b","build")
    for tr in ("worktree","staged","default"):
        if tr=="staged": r.git("add","-A"); q.git("add","-A")
        a=r.check("--tree",tr); b=q.check("--tree",tr); st[tr,"main",a.code,"build",b.code]+=1
        A=collections.Counter((e["code"],e["location"],e["message"]) for e in a.j["errors"]); BB=collections.Counter((e["code"],e["location"],e["message"]) for e in b.j["errors"])
        for sign,D in (("-",A-BB),("+",BB-A)):
            for (co,lo,m) in D:
                f=lo.split(":"); line=""
                try: line=(q.p/f[0]).read_text().splitlines()[int(f[1])-1] if len(f)>1 else ""
                except Exception: pass
                key=(sign,co,"GREEN->RED" if not a.code and b.code else "", "own" if "priv::" in line else "","internal" if "INTERNAL" in str(co) else "")
                st[key]+=1; ex[key].append((s,tr,lo,line[:90],m[:130]))
for k,v in sorted(st.items(),key=str): print(k,v)
for k,v in ex.items(): print(k); [print("    ",x) for x in v[:4]]
