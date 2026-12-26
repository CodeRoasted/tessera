import subprocess,tomllib,collections,sys
R="/tmp/claude-0/s/575538055764/scratchpad/wt-j3-rule"
def g(*a): return subprocess.run(["git","-C",R,*a],capture_output=True).stdout
cs=g("rev-list","HEAD").decode().split(); print(len(cs),"commits")
p=subprocess.run(["git","-C",R,"cat-file","--batch-check=%(objectname) %(objecttype)"],input="".join(f"{c}:.tessera/registries.toml\n{c}:.tessera/moves\n" for c in cs).encode(),capture_output=True).stdout.decode().splitlines()
conf=collections.Counter(x if x.endswith("missing") else x.split()[0] for x in p[::2]); mv={x.split()[0] for x in p[1::2] if x.endswith("blob")}
miss=sum(v for k,v in conf.items() if k.endswith("missing")); bad=0
for k,v in conf.items():
    if not k.endswith("missing"):
        try: tomllib.loads(g("cat-file","blob",k).decode())
        except Exception as e: bad+=v; print("bad",k,v,str(e)[:80])
print("configurations",len(conf),"commits without one",miss,"commits whose configuration does not parse",bad)
rel=set(); size=0
for m in mv:
    d=g("cat-file","blob",m); size+=len(d); rel|={l for l in d.decode("utf-8","replace").splitlines() if l.startswith("relink\t")}
print("moves versions",len(mv),"bytes",size,"distinct relink lines",len(rel),"now",sum(l.startswith("relink\t") for l in g("show","HEAD:.tessera/moves").decode().splitlines())); print("\n".join(sorted(rel)[:10]))
