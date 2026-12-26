import json,hist,re,collections,functools
hist.secs=functools.lru_cache(None)(hist.secs)
un={f.split("::")[1] for f,_ in json.load(open("self.json"))}
by=collections.defaultdict(lambda:collections.defaultdict(dict))
P=re.compile(r"([^/]*)\.md$")
def num(path):
    for p,f in hist.FOLD.items():
        if path.startswith(f+"/") or (f.split("/")[-1]+"/") in path and "/" in path:
            m=re.match(r"(?:.*/)(?:[A-Z]+-)?0*(\d+)[-.]",path)
            if m and f"/{f.split('/')[-1]}/" in "/"+path: return f"{p}-{m[1]}"
for ids,s,ch in hist.log():
    for path,o,n in ch:
        e=num(path)
        if e and set(n)!={"0"}:
            for lev,k,t,b in hist.secs(hist.text(n)):
                if k: by[e][k].setdefault((t),[]).append((ids[0][:9],s[:50],len("\n".join(b)),hash("\n".join(b))))
tot=0
tip=set()
for e,ks in by.items():
    for k,ts in ks.items():
        if len(ts)>1 and f"{e}.{k}" not in un:
            tot+=1; print(f"{e}.{k}",[(t,v[0][:3]) for t,v in ts.items()])
print(tot, "addresses of any version with more than one title, not among the 12")
