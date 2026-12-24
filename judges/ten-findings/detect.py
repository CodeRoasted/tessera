"""Finding 4: the configuration diffs (`setup detect`, `setup declare`, `registry move`) applied by git, byte for byte."""
from lib import *
import random,collections
from scoped import CFG
seed=int(sys.argv[1]);N=int(sys.argv[2]);b="build"
st=collections.Counter();bad=[]
base=CFG.split("[registries.req]")[0]
import time;t0=time.time()
for s in range(seed,seed+N):
    if time.time()-t0>280: print("stopped",s);break
    rng=random.Random(s); cfg=(base.split("[registries.dec.document]")[0] if s%2 else base).rstrip("\n")
    cfg+=rng.choice(["","\n","\n\n","\n# end","\n# é \u2028 x","\n# ff \x7f"[:6],"\n# nel \u0085 y\n"])
    if rng.random()<.4: cfg=cfg.replace("\n","\r\n")
    elif rng.random()<.3: cfg=cfg.replace('\n[allocator]','\r\n[allocator]')
    r=fresh("det",{".tessera/registries.toml":cfg,**({"docs/dec/001-a.md":"# A\n\n## 1. F\n\nx\n","docs/dec/002-b.md":"# B\n\n## 1. F\n\ny\n"} if s%2 else {"docs/dec/DEC-1.md":"# DEC-1 A\n"}),"notes/001-a.md":"# A\n","notes/002-b.md":"# B\n","notes/003-c.md":"# C\n"},b)
    d=r.t("setup","converge")
    if d.code and not s%2: st["refused "+str(re.findall("E-[A-Z-]+",d.t)[:1])]+=1; continue
    r.land()
    for cmd in ((["setup","detect","--shape"],) if s%2 else (["registry","move","dec","--path","docs/zz"],)):
        a=r.copy("a"); w=r.copy("wr"); p=a.t(*cmd,"--plan"); 
        if p.code==2 or "E-CLI" in p.t: 
            pj=a.t(*cmd,"--json"); st["usage",cmd[1],p.t[:140]]+=1; continue
        diff=re.search(rb"(?ms)^--- a/.*?(?=^(?![-+ @\\]))|^--- a/.*\Z",p.stdout)
        J=a.t(*cmd,"--plan","--json"); 
        try: dj=json.loads(J.out).get("diff")
        except Exception: dj=None
        q=w.t(*cmd)
        if dj is None: st["no diff",cmd[1],p.code,(re.findall("E-[A-Z-]+",p.t) or [""])[0]]+=1; continue
        if not dj: st["empty",cmd[1]]+=1; continue
        g=a.sh(["git","apply","-"],data=dj.encode()); same=a.r(".tessera/registries.toml")==w.r(".tessera/registries.toml")
        st["ok" if not g.code and same else "BROKEN",cmd[1]]+=1
        if g.code or not same: bad.append((s,cmd,g.err[:200],q.code,q.t[:200],dj[:200],repr(cfg[-30:])))
for k,v in st.items(): print(k,v)
[print(x) for x in bad[:8]]
