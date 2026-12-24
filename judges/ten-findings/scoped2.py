from scoped import *
import collections
res={}
for b in("build","main"):
    r,lines,d=run(b); res[b]=collections.Counter((e["code"],e["location"],e["message"],e.get("next")) for e in d.j["errors"]); print(b,sum(res[b].values()))
    if b=="build": 
        by={}
        for e in d.j["errors"]:
            f,l,c=(e["location"].split(":")+["0","0"])[:3]; by.setdefault(f,{}).setdefault(int(l),[]).append((int(c),e["code"]))
        for k,(i,c) in enumerate(lines):
            x=by.get("bare.txt",{}).get(2*k+1,[]); y=by.get("own.txt",{}).get(2*k+1,[])
            if [a[1] for a in x]!=[a[1] for a in y]: res.setdefault("txt",{}).setdefault(c,[]).append((i,x,y))
for c,v in res["txt"].items(): print("TXT",repr(c),len(v),v[:2])
for a,b in(("build","main"),("main","build")):
    g=collections.defaultdict(list)
    for (code,loc,m,n),k in (res[a]-res[b]).items():
        f,l=loc.split(":")[:2]; g[f,code,"draft" if "-draft-" in m else ("0" if re.search(r"-0+\d",m) else "plain")].append((loc,m[:110],lines[(int(l)-1)//2] if f!="z.txt" else ""))
    print("only in",a)
    for k,v in g.items(): print("  ",k,len(v),v[:2])
