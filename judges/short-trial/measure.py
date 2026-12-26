"""How the documents of this project's six directory Registries came to the paths their Ledger recorded."""
import subprocess, collections, sys, time
R="/tmp/claude-0/s/575538055764/scratchpad/wt-short"; TIP="b29b85ad"
def g(*a,i=None): return subprocess.run(["git","-C",R,*a],input=i,capture_output=True,check=True).stdout
base={"adr":"docs/adr","cases":"src/tessr/manual/cases","examples":"src/tessr/manual/examples","kb-guide":"docs/kb-guide","user-guide":"docs/user-guide","user-guide-depth":"docs/user-guide-depth"}
paths={}; first={}
for k,b in base.items():
    ref=f"refs/tessera/fetched/origin/{k}"
    for c in g("rev-list","--reverse","--topo-order",ref).decode().split():
        op=g("log","-1","--format=%s",c).decode().strip()
        for l in subprocess.run(["git","-C",R,"show",f"{c}:entries"],capture_output=True).stdout.decode().splitlines():
            f=l.split("\t")
            if len(f)>2 and f[2]:
                paths[f"{b}/{f[2]}"]=(k,f[0]); first.setdefault((k,f[0]),(op,f"{b}/{f[2]}"))
print(len(first),"entries,",len(paths),"recorded paths")
print(collections.Counter(op.split()[0]+" "+(op.split()+[""])[1][:9] if 0 else op.split(":")[0].split()[0] for op,_ in first.values()))
t=time.time()
out=g("log","--topo-order","--reverse","--full-history","-m","--root","-r","--raw","--no-renames","--no-abbrev","--diff-filter=ADT","--format=C %H %P","-z",TIP,"--",*paths)
print("log",round(time.time()-t,1),"s")
arr=collections.defaultdict(list); dep=collections.defaultdict(list); par={}
cur=None; toks=out.decode().split("\0"); i=0
while i<len(toks):
    x=toks[i].lstrip("\n")
    if x.startswith("C "): cur=x.split()[1]; par[cur]=x.split()[2:]; i+=1; continue
    if x.startswith(":"):
        m=x.split(); p=toks[i+1]; (arr if m[4][0]=="A" else dep)[paths[p]].append((cur,p,m[3] if m[4][0]=="A" else m[2])); i+=2; continue
    i+=1
one=sum(len(v)==1 for v in arr.values()); print("arrivals: documents with one",one,"with more",len(arr)-one,"never",len(first)-len(arr),"| with a departure",len(dep))
births=collections.Counter()
for e in first:
    op,p=first[e]; a=arr.get(e,[])
    if not a: births["no arrival",op.split(":")[0].split()[0]]+=1; continue
    births[("first arrival at the first recorded path" if a[0][1]==p else "elsewhere"),op.split()[0]]+=1
for k,v in births.items(): print(v,k)
merges=sum(all(len(par[c])>1 for c,_,_ in v[1:]) for v in arr.values() if len(v)>1); print("more arrivals, all later ones in merges:",merges)
import re
n=collections.Counter()
for p,e in paths.items():
    r=subprocess.run(["git","-C",R,"show",f"{TIP}:{p}"],capture_output=True)
    n[first[e][0].split()[0]]+=len(re.findall(rb"(?m)^#{2,6} \d+",r.stdout))
print("numbered headings at the tip, by how the Entry came to the Ledger:",dict(n))
