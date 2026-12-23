"""Heading rows of this repository: retitled in place, and what "nothing kept" says; a row put at its neighbours. Read-only."""
# heading rows of this repository: retitled in place, and kept no line of its own
import re,subprocess,sys
g=lambda *a: subprocess.run(["git","-C",sys.argv[1],*a],capture_output=True).stdout.decode("utf-8","replace")
for path,pre in (("docs/acceptance-criteria.md","AC"),("docs/rulings.md","RUL")):
    def rows(c):
        t=g("show",f"{c}:{path}"); h=list(re.finditer(rf"^## {pre}-(\d+) — (.*)$",t,re.M)); o={}
        for i,m in enumerate(h):
            e=h[i+1].start() if i+1<len(h) else len(t)
            o[m[1]]=(m[2],{l.strip() for l in t[m.end():e].splitlines() if l.strip() and not l.startswith("#") and not re.search(rf"(?<!\d){m[1]}(?!\d)",l)})
        return o
    prev=None; n=bad=0
    for c in g("log","--first-parent","--reverse","--format=%H","origin/main","--",path).split():
        now=rows(c)
        if prev:
            for k in now.keys()&prev.keys():
                if now[k][0]!=prev[k][0]:
                    n+=1; s=now[k][1]&prev[k][1]
                    for j in prev:
                        if j!=k: s=s-prev[j][1]
                    if not s: bad+=1; print("  ",c[:12],k,prev[k][0][:70],"->",now[k][0][:70])
        prev=now
    ks=sorted(prev,key=int); t=c2=0
    for i,k in enumerate(ks):
        for j in ks[max(0,i-10):i]+ks[i+1:i+11]:
            t+=1; s=prev[k][1]&prev[j][1]
            for o in prev:
                if o not in(k,j): s=s-prev[o][1]
            c2+=not s
    print(pre,"retitled",n,"called another",bad,"| put in place",t,"caught",c2)
