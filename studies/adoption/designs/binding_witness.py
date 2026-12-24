"""For each number this repository minted: does the document, where it first lands on origin/main and wherever its
life passes, hold the bytes or the title the Ledger granted?"""
import re, subprocess, sys, hashlib
def g(*a): return subprocess.run(["git","-C",sys.argv[1],*a],capture_output=True).stdout
def oid(b): return hashlib.sha1(b"blob %d\0"%len(b)+b).hexdigest()
for reg,pre,path in (("rulings","RUL","docs/rulings.md"),("acceptance","AC","docs/acceptance-criteria.md"),("adr","ADR","docs/adr"),("cases","UC","src/tessr/manual/cases"),("examples","EX","src/tessr/manual/examples")):
    ref="refs/tessera/fetched/origin/"+reg
    minted={}
    for c in g("rev-list","--reverse",ref).decode().split():
        op=g("show",c+":op").decode(); rows={l.split("\t")[0]:l.split("\t") for l in g("show",c+":entries").decode().splitlines()}
        for l in op.splitlines():
            m=re.match(r"mint (\d+) (.*)",l)
            if m: minted[m[1]]=(m[2],rows[m[1]][3],rows[m[1]][2])
    print(reg,"minted",len(minted))
    first={}; 
    commits=g("rev-list","--reverse","--topo-order","--full-history","origin/main","--",path).decode().split()
    res={}
    for c in commits:
        if path.endswith(".md"):
            t=g("show",c+":"+path).replace(b"\r\n",b"\n"); 
            hs=[(m.start(),m[1].decode(),m[2].decode()) for m in re.finditer(rb"^## "+pre.encode()+rb"-(\d+) \xe2\x80\x94 (.*)$",t,re.M)]
            for i,(s,n,ti) in enumerate(hs):
                if n in minted and res.get(n,("",))[0]!="both":
                    e=hs[i+1][0] if i+1<len(hs) else len(t)
                    raw=t[s:e]; b=minted[n][1] in {oid(raw),oid(raw.rstrip()+b"\n"),oid(raw.rstrip())}
                    ok=ti==minted[n][0]
                    if n not in first: first[n]=(b,ok,ti)
                    a=res.get(n,("",False,False)); a=("",a[1] or b,a[2] or ok); res[n]=("both",)+a[1:] if a[1] and a[2] else a
        else:
            for l in g("ls-tree","-r",c,path+"/").decode().splitlines():
                meta,p=l.split("\t"); b=meta.split()[2]
                for n in minted:
                    if p==path+"/"+minted[n][2] or re.search(r"/"+pre+r"-0*"+n+r"-",p):
                        if n in res and res[n][1] and res[n][2]: continue
                        h=re.search(r"^# (?:\S+ — )?(.*)$",g("cat-file","blob",b).decode(),re.M); ti=h[1] if h else ""
                        if n not in first: first[n]=(b==minted[n][1],ti==minted[n][0],ti)
                        a=res.get(n,("",False,False)); res[n]=("",a[1] or b==minted[n][1],a[2] or ti==minted[n][0])
    from collections import Counter
    print("  first commit holding it (bytes,title):",Counter(v[:2] for v in first.values()))
    print("  whole life (bytes,title):",Counter(v[1:] for v in res.values()), "never on main:",sorted(set(minted)-set(first),key=int)[:20])
    for n,v in first.items():
        if not v[0] and not v[1]: print("   ",n,"granted:",minted[n][0][:110],"| first:",v[2][:110],"| life:",res[n][1:])
