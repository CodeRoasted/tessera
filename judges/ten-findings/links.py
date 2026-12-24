"""Finding 3: refused forms whose titles hold links in many spellings: twins of the plain title, never an internal error."""
from lib import *
import random,time,collections
from scoped import CFG
seed=int(sys.argv[1]);N=int(sys.argv[2]);b=sys.argv[3] if len(sys.argv)>3 else "build"
base_cfg=CFG.split("[registries.req]")[0]
LINKS=[" [x](http://a.example)"," [x](<a b.md>)"," [x](../../n.md)"," ![i](http://i.e)"," [![i](http://i.e)](http://o.e)"," [a [b](http://c.e) d](http://e.e)"," `[z](q)`"," \\[x](http://a.e)"," [x](http://a.e \"t ](\")"," [x] (http://a.e)"," [2. y](http://a.e)"," [x](http://a.e/2.)"," [r][ref]"," [ref]"," <http://u.e/](>"," [x]()"," ](","[x](http://a.e){#2}"," [x](DEC-1.md#1)"," **[x](http://a.e)**"," [x](http://a.e/(p))"," [x](http://a.e) [y](http://b.e)"," [x](http://a.e)\t#"," <a name=\"2\">[x](http://a.e)</a>"]
SY=["{label}. ","{id}.{label} — ","§{label} "," {{#{label}}}"]
st=collections.Counter();bad=[];t0=time.time()
for s in range(seed,seed+N):
    if time.time()-t0>280: print("stopped",s);break
    rng=random.Random(s); sy=rng.choice(SY); req=rng.random()<.6; at_end=sy.startswith(" ")
    cfg=base_cfg.replace('syntax = "{label}. "',f'syntax = "{sy}"'+('\nat = "end"' if at_end else '')+("\nrequired = true" if req else ""))
    plans=[]
    for n in range(1,31):
        heads=[]; labs=[1,2,3][:rng.choice([1,2,3])]
        fault=rng.choice(["none","missing","twice","twice3","other"])
        if fault=="missing": labs.append(None)
        if fault=="twice": labs.append(1)
        if fault=="twice3": labs+=[1,2]
        if fault=="other": labs.append("zz")
        if rng.random()<.5: rng.shuffle(labs)
        for i,l in enumerate(labs): heads.append((l,f"T{i}",rng.choice(LINKS) if rng.random()<.7 else "",rng.choice([2,2,2,3])))
        plans.append((n,heads))
    def H(n,l,t,lk):
        if l is None: return t+lk
        x=sy.replace("{id}",f"DEC-{n}").replace("{label}",str(l)).replace("{{","{").replace("}}","}")
        return t+lk+x if at_end else x+t+lk
    def doc(n,heads,linked,body="B"): return f"# DEC-{n} E\n\n"+"".join(f"{'#'*lv} {H(n,l,t,lk if linked else '')}\n\n{body} {i}.\n\n" for i,(l,t,lk,lv) in enumerate(heads))+"[ref]: http://r.e\n"
    cites="".join(f"c{n} DEC-{n}.{k}\n" for n,_ in plans for k in(1,2,3,9))
    res={}
    good=lambda n:f"# DEC-{n} E\n\n## {H(n,1,'T0','')}\n\nB 0.\n"
    linked_good=lambda n,hs:doc(n,[h for h in hs if h[0]==1][:1],True)
    for tw in ("plain","linked"):
        first={f"docs/dec/DEC-{n}.md":doc(n,[h for h in hs if h[0]==1][:1],tw=="linked") for n,hs in plans}
        r=fresh("links",{**first,".tessera/registries.toml":cfg,"docs/dec/x.txt":"x","n.md":"n\n","cites.txt":"".join(f"c{n} DEC-{n}.1\n" for n,_ in plans)},b)
        d=r.t("setup","converge")
        if d.code: res[tw]=[("SETUP "+(re.findall("E-[A-Z-]+",d.t) or ["?"])[0],d.t[:200])]; continue
        r.land(); out=[]
        for n,hs in plans: r.w(f"docs/dec/DEC-{n}.md",doc(n,hs,tw=="linked"))
        r.w("cites.txt",cites); out+=[("wt",)+x for x in r.check().f]
        r.land()   # the refused form lands
        out+=[("landed",)+x for x in r.check().f]
        for n,hs in plans:  # repair: section 1 retitled, body kept
            i,h=next((i,h) for i,h in enumerate(hs) if h[0]==1); l,t,lk,lv=h
            r.w(f"docs/dec/DEC-{n}.md",f"# DEC-{n} E\n\n## {H(n,1,'New',lk if tw=='linked' else '')}\n\nB {i}.\n")
        r.w("cites.txt","".join(f"c{n} DEC-{n}.1\n" for n,_ in plans)); r.git("add","-A"); d=r.check("--tree","staged"); out+=[("repair",)+x for x in d.f]
        res[tw]=out
    norm=lambda v:sorted((x[0],x[1],":".join(str(x[2]).split(":")[:2])) if len(x)>2 else tuple(x) for x in v if len(x)<3 or not x[1].startswith("E-LINK"))
    st["findings plain"]+=len(res["plain"]); 
    if any("INTERNAL" in str(x) for v in res.values() for x in v): st["INTERNAL"]+=1; bad.append((s,sy,"INTERNAL",[x for v in res.values() for x in v if "INTERNAL" in str(x)][:2]))
    A,B2=collections.Counter(norm(res["plain"])),collections.Counter(norm(res["linked"]))
    if A!=B2:
        for x in list((B2-A))[:4]+list((A-B2))[:4]:
            m=re.search(r"DEC-(\d+)\.md",str(x[-1])); n=int(m[1]) if m else None
            if x[-1].startswith("cites.txt"): n=(int(x[-1].split(":")[1])-1)//4+1 if x[0]!="repair" else int(x[-1].split(":")[1])
            bad.append((s,sy,req,"linked only" if x in B2-A else "plain only",x,dict(plans).get(n)))
        st["differ"]+=1
    else: st["same"]+=1
print(st); print(len(bad)); [print(x) for x in bad[:25]]
