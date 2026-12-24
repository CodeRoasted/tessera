"""Finding 1 and 8: every token in every context, bare and after the own scope; findings must be twins."""
from lib import *
import sys
CFG='''schema = 15

[project]
name = "landed"
scope = "priv"

[allocator]
remote = "origin"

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

[registries.req]
prefix = "REQ"
title = "Req"
counter_start = 1
cite_policy = "strict"
[registries.req.storage]
kind = "directory"
path = "docs/req"
file_name = "{PREFIX}-{n:03}.md"
[registries.req.document]
kind = "markdown"
[[registries.req.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
'''
body="\n\n## 1. First\n\nText one.\n\n## 2. Second\n\nText two.\n"
F={".tessera/registries.toml":CFG,"docs/dec/DEC-1.md":"# DEC-1 One"+body,"docs/dec/DEC-2.md":"# DEC-2 Two"+body,
 "docs/req/REQ-001.md":"# REQ-1 One"+body,"docs/req/REQ-002.md":"# REQ-2 Two"+body,"a.md":"# a\n"}
ids=[f"{p}-{z}{n}{s}" for p in("DEC","REQ") for z in("","0","00","000") for n in("1","2","77","0") for s in("",".1",".2",".9",".02",".1.1",".")]
ids+=[f"{p}-draft-{d}-{k}{s}" for p in("DEC","REQ") for d in("3f9a1c","3f9a1") for k in("1","01") for s in("",".2")]
ids+=["dec-1","DECX-1","DEC-1x","DEC-1-2","DEC_1","XDEC-1","DEC--1","DEC-1::2"]
ctx=["{}","See {}.","({})","**{}**","_{}_","| {} |","> {}","- {}","# {}","`{}`","    {}","[{}](a.md)","[x](<{}>)","[x]({})","[x](a.md#{})","<!-- {} -->","x{}","x-{}","_{}","a::{}","é{}","/{}","http://e.com/{}","\t{}","{} {}","{},{}","\"{}\"","{}'s","#{}","@{}","{}::x",":{}",":: {}", "<{}>","`` {} ``","[y]: {}","&{}","\u2028{}","\x0c{}"]
def run(b):
    r=fresh("scoped-"+b,F,b); r.t("setup","converge",ok=True); 
    if r.git("status","--porcelain"): r.land()
    lines=[(i,c) for i in ids for c in ctx]
    A="priv::"
    # one paragraph each; .md and .txt
    bare="\n\n".join(c.replace("{}",i) for i,c in lines)+"\n"; sc="\n\n".join(c.replace("{}",A+i) for i,c in lines)+"\n"
    r.w("bare.md",bare); r.w("own.md",sc); r.w("bare.txt",bare); r.w("own.txt",sc); r.w("z.txt","See a pub::DEC-1 and xpriv::DEC-01 x-priv::DEC-01 Priv::DEC-1\n"); r.git("add","-A")
    d=r.check("--tree","staged"); return r,lines,d
if __name__=="__main__":
    b=sys.argv[1] if len(sys.argv)>1 else "build"
    r,lines,d=run(b); by={}
    for e in d.j["errors"]:
        f,l,c=(e["location"].split(":")+["0","0"])[:3]; by.setdefault(f,{}).setdefault(int(l),[]).append((int(c),e["code"],e["message"],e.get("next"),str(e.get("expected")),str(e.get("found"))))
    print("codes",{f:len(v) for f,v in by.items()}, d.code); print(by.get("z.txt"))
    import collections
    for ext in("md","txt"):
        diffs=collections.Counter(); ex={}; n=0
        for k,(i,c) in enumerate(lines):
            # physical lines: U+2028 and FF are not LF
            ln=2*k+1; x=sorted(by.get("bare."+ext,{}).get(ln,[])); y=sorted(by.get("own."+ext,{}).get(ln,[]))
            parts=c.split("{}")
            def shift(col):  # col in bare -> own
                pos=1; add=0
                for j,p in enumerate(parts[:-1]):
                    pos+=len(p)
                    if col>=pos: add+=6
                    pos+=len(i)
                return col+add
            want=[(shift(a),*rest) for a,*rest in x]
            strip=lambda v:[(a,b1,m.replace("priv::",""),str(nx).replace("priv::",""),ee.replace("priv::",""),ff.replace("priv::","")) for a,b1,m,nx,ee,ff in v]
            n+=len(x)
            if strip(want)!=strip(y): diffs[c]+=1; ex.setdefault(c,[]).append((i,x,y))
        print(ext,"lines",len(lines),"bare findings",n,"contexts that differ",dict(diffs))
        for c,v in ex.items():
            for i,x,y in v[:3]: print("  ",repr(c),i,"\n      BARE",x,"\n      OWN ",y)
