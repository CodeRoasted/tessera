"""node_facts(every=True): each node of a document whose numbers repeat reads as in the document whose numbers do not."""
import random,re,sys,tomllib
from pathlib import Path
from tessr.citations import identity
from tessr.foundation.gitio import Git
from tessr.documents import forms
from types import SimpleNamespace
from tessr.config.config import Registry
import inspect
from tessr.config import config
R=Path("/tmp/claude-0/s/575538055764/scratchpad/wt-j2-rule")
git=Git(R); st=config.validate_worktree(git); adr=st.registries["adr"]
rng=random.Random(int(sys.argv[1]) if len(sys.argv)>1 else 1); n=dup=links=0
T=["Second","[Second](a.md)","[Se](b.md)[cond](c.md#x)","S `](x)` t","Third [r][r]","![i](p.png) x","\\[a](b)","[A](<b c.md> \"t\")"]
B=["w.","See [x](y.md).","","```\n## 2. No\n```","> ## 3. q","- a\n  ## 4. b","[r]: z.md","### Sub no label","a\n\n[l](m.md)"]
for _ in range(int(sys.argv[2]) if len(sys.argv)>2 else 4000):
    k=rng.randrange(2,6); nums=[rng.randrange(1,4) for _ in range(k)]
    body=[(rng.choice(T),rng.choice(B),rng.random()<.3) for _ in range(k)]; eol=rng.choice(["\n","\r\n"])
    def doc(ns): return ("# ADR-1 — E\n"+"".join(f"\n## {a}. {t}\n\n{b}\n"+(f"\n### {a}.1. {t}\n\nk {i}\n" if s else "") for i,(a,(t,b,s)) in enumerate(zip(ns,body)))).replace("\n",eol).encode()
    a=identity.node_facts(git,doc(nums),"ADR-1",adr,every=True); u=[i+11 for i in range(k)]
    b=identity.node_facts(git,doc(u),"ADR-1",adr,every=True)
    top=lambda f,ns:[(x.address,x.identity,x.empty,x.rooted_body if not re.search(r"\.\d+\.\d",x.address) else x.body) for x in f]
    # bodies hold the number of a sub-heading: compared where the section has none
    nb=forms.node_table(doc(nums),"ADR-1",adr.form,adr.slugs).nodes
    assert len(a)==len(nb),(doc(nums))
    if len(a)!=len(b): print("LEN",doc(nums),[x.address for x in a],[x.address for x in b]); break
    n+=1; dup+=len(set(nums))<k; links+=any("](" in t for t,_,_ in body)
    for x,y in zip(a,b):
        same=(x.title,x.identity,x.empty)==(y.title,y.identity,y.empty)
        subs=re.search(r"### \d+\.1\.".encode(),doc(nums))
        if not same or (not subs and (x.body,x.rooted_body)!=(y.body,y.rooted_body)): print("DIFF",doc(nums),x,y); sys.exit(1)
    if len(set(nums))==k and nums==sorted(nums):
        assert identity.node_facts(git,doc(nums),"ADR-1",adr)==a
print(n,"documents,",dup,"with an Address given twice,",links,"with a link in a title: every node reads the same")
