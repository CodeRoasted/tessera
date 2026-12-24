"""Finding 10: check exit 0 on the working tree against the commit the real hook then makes, on random candidate sets."""
from lib import *
import sys,random,collections
seed=int(sys.argv[1]);N=int(sys.argv[2]); T0=sys.argv[3] if len(sys.argv)>3 else "plain"
C='''schema = 15

[project]
name = "landed"

[allocator]
remote = "origin"

[policy]
adopt_on_commit = true
%s
[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1
[registries.dec.storage]
kind = "directory"
path = "docs/dec"
[registries.dec.document]
kind = "markdown"
[[registries.dec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = true

[registries.req]
prefix = "REQ"
title = "Req"
counter_start = 1
[registries.req.storage]
kind = "directory"
path = "docs/req"
file_name = "{n:03}-{title}.md"

[registries.rul]
prefix = "RUL"
title = "Rul"
counter_start = 1
[registries.rul.storage]
kind = "file"
path = "docs/rul.md"
[registries.rul.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[registries.tab]
prefix = "TAB"
title = "Tab"
counter_start = 1
[registries.tab.storage]
kind = "file"
path = "docs/tab.md"
[registries.tab.rows]
on = "table"
column = "Id"
key = "id"
title_column = "What"
'''
SHAPE='''
[registries.req.shape]
max_lines = 6

[[registries.req.shape.sections]]
title = "Why"
[registries.rul.shape]
max_lines = 4
'''
B="\n\n## 1. First\n\nText.\n"
F={"docs/dec/DEC-1.md":"# DEC-1 A"+B,"docs/dec/DEC-2.md":"# DEC-2 B"+B,"docs/dec/DEC-4.md":"# DEC-4 D"+B,"docs/req/001-one.md":"# One\n","docs/req/002-two.md":"# Two\n",
 "docs/rul.md":"# R\n\n## RUL-1 — One\n\nx\n\n## RUL-2 — Two\n\ny\n","docs/tab.md":"# T\n\n| Id | What |\n|---|---|\n| TAB-1 | a |\n| TAB-2 | b |\n","n.md":"See DEC-1.\n"}
def cand(rng,r,log):
    k=rng.randrange(26); n=rng.choice([1,2,3,3,4,5,5,6,7,40]); app=lambda f,t:r.w(f,r.r(f)+t.encode())
    body=rng.choice([f"# X{B}"]*4+["","# X\n","# X\n\n## Unlabelled\n\nx\n",f"# X{B}\nSee DEC-1.1.\n",f"# X{B}\nSee DEC-99.\n",f"# X{B}\nSee DEC-{n}.\n",f"# DEC-{n} X{B}","# X\n\n## 1. a\n\n## 1. b\n"])
    if k<7: r.w(f"docs/dec/DEC-{n}.md" if n not in(1,2,4) or rng.random()<.2 else f"docs/dec/DEC-{n+20}.md",body); log.append(f"DEC-{n} {body!r:.30}")
    elif k==7: r.w(f"docs/dec/loose{n}.md",body); log.append("loose"+body[:20])
    elif k==8: r.w(f"docs/dec/REQ-{n}.md",body); log.append(f"foreign-prefix REQ-{n}")
    elif k==9: r.w(f"docs/dec/sub/DEC-{n}.md",body); log.append(f"sub DEC-{n}")
    elif k==10: r.w(f"docs/dec/dec-{n}.md",body); log.append(f"lower dec-{n}")
    elif k==11: r.w(f"docs/dec/DEC-0{n}.md",body); log.append(f"pad DEC-0{n}")
    elif k in(12,13): r.w(f"docs/req/{n:03}-{rng.choice(['one','x','y'])}.md",body); log.append(f"req {n}")
    elif k==14: r.w(f"docs/req/{n}-short.md",body); log.append(f"req unpadded {n}")
    elif k==15: r.w(f"docs/req/plain{n}.md",body); log.append("req unnumbered")
    elif k==16: r.w(f"docs/req/DEC-{n}-x.md",body); log.append("req foreign")
    elif k in(17,18): app("docs/rul.md",f"\n## RUL-{n} — T\n\nz\n"); log.append(f"rul {n}")
    elif k==19: app("docs/rul.md","\n## Loose heading\n\nz\n"); log.append("rul loose")
    elif k==20: app("docs/tab.md",f"| TAB-{n} | c |\n"); log.append(f"tab {n}")
    elif k==21: app("docs/tab.md",rng.choice(["|  | c |\n","| x | c |\n","| DEC-3 | c |\n"])); log.append("tab odd")
    elif k==22: (r.p/"docs/dec/DEC-2.md").rename(r.p/f"docs/dec/DEC-{n+30}.md") if (r.p/"docs/dec/DEC-2.md").exists() else 0; log.append("mv DEC-2 -> "+str(n+30))
    elif k==23: r.w("n.md",f"See DEC-{n} and DEC-{n}.1\n"); log.append(f"cite DEC-{n}")
    elif k==24: r.w(f"docs/dec/DEC-{n+10}.txt","x"); log.append("txt")
    elif k==25: r.w(f"docs/dec/aux{n}.md" if rng.random()<.5 else f"docs/req/00{n%9}-aux.md","# x\n"); log.append("aux")
if __name__=="__main__":
    base=fresh(f"adopt-{seed}",{**F,".tessera/registries.toml":C%('draft = "all"\n' if T0=="drafts0" else "")}); base.t("setup","converge",ok=True); base.t("setup","hooks",ok=True); base.land()
    if T0=="shape": base.w(".tessera/registries.toml",base.r(".tessera/registries.toml").decode()+SHAPE); base.land()
    if T0=="drafts": base.git("switch","-q","-c","work"); print(base.t("draft","start",ok=True).t[:200]); base.commit("drafting")
    # DEC-4 retired, DEC-5 released by a mint never landed? a mint raises the counter
    st=collections.Counter(); out=[]
    import time; t0=time.time()
    for s in range(seed,seed+N):
        if time.time()-t0>290: print('stopped before',s); break
        rng=random.Random(s); r=base.copy("c"); log=[]
        subprocess.run(["rm","-rf",str(base.p.parent/"oc.git")]); subprocess.run(["cp","-r",str(base.p.parent/"o.git"),str(base.p.parent/"oc.git")]); r.git("remote","set-url","origin",str(base.p.parent/"oc.git"))
        for _ in range(rng.choice([1,1,2,2,3])): cand(rng,r,log)
        st_mode=rng.choice(["un","staged","part"])
        if st_mode=="staged": r.git("add","-A")
        d=r.check(); txt=r.t("check"); m=R(r.p,"main"); 
        notice=re.search(r"adopts (\d+) candidate",txt.t); cnt=int(notice[1]) if notice else 0
        if (txt.code==0)!=(d.code==0): out.append((s,"json/text exits differ",log))
        mm=r.copy("m","main"); dm=mm.check()
        r.git("add","-A"); c=r.sh(["git","commit","-m","x"]); adopted=len(re.findall(r"^adopted |adopted\t|: adopted|adopted ",c.t,re.M))
        empty="nothing to commit" in c.t
        if empty: st["empty"]+=1; continue
        ok=c.code==0
        st["check",d.code,"commit",ok,"main",dm.code]+=1
        if d.code==0 and not ok: out.append((s,"GREEN BUT REFUSED",log,c.t[:500]))
        if d.code and ok: out.append((s,"RED BUT PASSED", log,"main",dm.code,d.f,[e["message"][:120] for e in d.j["errors"]][:2]))
        if d.code==0 and ok: 
            ad=len([l for l in c.t.splitlines() if l.startswith("adopted")]); st["count ok" if ad==cnt else "COUNT"]+=1
            if ad!=cnt: out.append((s,"COUNT",log,cnt,ad,c.t[:300]))
        if s==seed: print(c.t[:600])
    for k,v in sorted(st.items(),key=str): print(k,v)
    seen=collections.Counter()
    for x in out:
        seen[x[1]]+=1
        if seen[x[1]]<=12: print(x)
    print(seen)
