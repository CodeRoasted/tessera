"""Finding 9: after a move, `mentions` is exactly the lines that still name an old path; the plan says the same."""
from lib import *
import random,time,collections
FILE=len(sys.argv)>4
from scoped import CFG
seed=int(sys.argv[1]);N=int(sys.argv[2]);b=sys.argv[3] if len(sys.argv)>3 else "build"
base=CFG.split("[registries.req]")[0].replace('path = "docs/dec"','path = "docs/dec"').replace('[project]','[project]')
st=collections.Counter();bad=[];t0=time.time()
for s in range(seed,seed+N):
    if time.time()-t0>280: print("stopped",s);break
    rng=random.Random(s); P=["docs/dec/DEC-1.md","docs/dec/DEC-2.md","docs/dec/DEC-3.md"]
    def lst(name):
        k=rng.choice(["","one","multi","glob","dup"]); 
        if not k: return ""
        q=lambda p: rng.choice([f'"{p}"',f"'{p}'"]) 
        items=[q(p) for p in rng.sample(P+["n.md"],rng.choice([1,2,3]))]
        if k=="dup": items=[items[0]]
        if k=="glob" and name!="debt": items.append('"docs/dec/*.md"')
        c=rng.choice([""," # was docs/dec/DEC-1.md"," # docs/dec/DEC-2.md, docs/dec/DEC-1.md","  # x"])
        if k=="multi": return f"{name} = [{c}\n"+"".join(f"  {i},{rng.choice(['',c])}\n" for i in items)+"]\n"
        return f"{name} = [{', '.join(items)}]{c}\n"
    cit="[citations]\n"+lst("debt")+lst("history")+lst("exclude")
    cfg=base; pos=rng.random()<.5; note=rng.choice(["","# docs/dec/DEC-1.md is old\n",'# "docs/dec/DEC-2.md"\n'])
    if pos: cfg=cfg.replace("[registries.dec]",note+cit+"\n[registries.dec]",1)
    else: cfg=cfg+"\n"+note+cit
    if rng.random()<.4: cfg=cfg.replace('path = "docs/dec"','path = "docs/dec" # docs/dec/DEC-1.md')
    if rng.random()<.3: cfg=cfg.replace('title = "Decisions"','title = "Decisions docs/dec/DEC-1.md"')
    if rng.random()<.3: cfg=cfg.replace("\n","\r\n")
    if FILE:
        P=["docs/rul.md"]; import re as _r
        cfg=_r.sub(r"docs/dec/DEC-\d\.md","docs/rul.md",cfg)
        k=rng.choice(["table","inline","dotted"]); c=rng.choice([""," # docs/rul.md, was here"])
        stor={"table":f'[registries.rul.storage]\nkind = "file"\npath = "docs/rul.md"{c}\n',"inline":"","dotted":""}[k]
        inl={"table":"","inline":f'storage = {{ kind = "file", path = \'docs/rul.md\' }}{c}\n',"dotted":f'storage.kind = "file"\nstorage.path = "docs/rul.md"{c}\n'}[k]
        nl="\r\n" if "\r\n" in cfg else "\n"
        cfg=cfg.rstrip()+nl+(f'\n[registries.rul]\nprefix = "RUL"\ntitle = "R"\ncounter_start = 1\n{inl}{stor}[registries.rul.rows]\non = "heading"\nlevel = 2\nsyntax = "{{id}} — {{title}}"\n').replace("\n",nl)
    F={**({"docs/rul.md":"# R\n\n## RUL-1 — A\n\nx\n"} if FILE else {}),".tessera/registries.toml":cfg,**{p:f"# DEC-{i+1}\n\nsee [o](DEC-{(i+1)%3+1}.md)\n" for i,p in enumerate(P)},"n.md":rng.choice(["see docs/rul.md docs/dec/DEC-1.md\n","[a](docs/rul.md) docs/rul.md\n","[a](docs/dec/DEC-1.md) docs/dec/DEC-1.md\n","[a](docs/dec/DEC-1.md)\n","x\n"]),"c.txt":"docs/dec/DEC-3.md docs/dec/DEC-9.md\n"}
    r=fresh("men",F,b); d=r.t("setup","converge")
    if d.code: st["setup refused "+(re.findall("E-[A-Z-]+",d.t) or ['?'])[0]]+=1; continue
    r.land(); a=rng.choice([["--path","docs/new"],["--path","docs/dec/sub"]]); 
    p=r.t("setup","declare","--help") if s==seed else None
    cmd=["registry","move","dec",*a]
    if FILE: cmd=["registry","move","rul","--path",rng.choice(["docs/r2.md","docs/rul.md.md","x.md"])]
    pl=r.t(*cmd,"--plan","--json"); q=r.t(*cmd,"--json")
    if q.code or pl.code: st["move refused",(re.findall("E-[A-Z-]+",q.t+pl.t) or [q.t[:100]])[0]]+=1; bad.append((s,"refused",cmd,q.t[:300])) if len(bad)<3 else 0; continue
    jp,jq=json.loads(pl.out),json.loads(q.out); key=lambda J:sorted((m["path"],m["line"]) for m in J.get("mentions",[]))
    want=[]
    for f in r.sh("git ls-files -z").stdout.decode().split("\0"):
        if not f or not (r.p/f).exists(): continue
        for i,l in enumerate((r.p/f).read_bytes().decode().split("\n")):
            if any(re.search(re.escape(x),l) for x in P): want.append((f,i+1))
    ok=key(jp)==key(jq)==sorted(want); st["ok" if ok else "BAD"]+=1; st["mentions"]+=len(want); st["config mentions"]+=sum(f.startswith(".tess") for f,_ in want)
    if not ok: bad.append((s,cmd,"missing",set(want)-set(key(jq)),"extra",set(key(jq))-set(want),"plan",key(jp)==key(jq)))
print(st);[print(x) for x in bad[:12]]
