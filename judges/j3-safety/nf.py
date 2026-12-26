import sys,random,hashlib,glob,tomllib
T,D=sys.argv[1:3]; sys.path.insert(0,T+'/src')
from tessr.citations import identity; from tessr.config import config as C
import tessr; print(tessr.__file__,file=sys.stderr)
class G:
    def object_oid(s,k,d): return hashlib.sha1(d).hexdigest()[:10]
raw=open(D+'/.tessera/registries.toml','rb').read(); base=tomllib.loads(raw.decode())
import copy
num=copy.deepcopy(base); num['registries']['adr']['document']={"kind":"markdown","labels":[{"on":"heading","shape":"number","syntax":"{label}. "}]}
regs=[]
for d in (base,num):
    st=C.state_from({C.REGISTRIES_FILE:d},None,raw); regs+=[st.registries['adr']]
R=random.Random(5)
H=["# T","## [a](b.md)","## 2. [a](c.md) x","## A {#one}","## B {#one} {#two}","## 2. Two","### 2.1. Sub","- 1. it","- 2. [x](y.md)","## ADR-2.3 — Oth","## Two","#### deep","[k](z.md)","text","","```","> ## q","A [s](t.md)\n---","## a \x00 [b](c)","## ADR-1.4 - z"]
def docs():
    for p in sorted(glob.glob(D+'/docs/adr/*.md'))[:45]: yield open(p,'rb').read()
    for i in range(20000): yield "\n".join(R.choice(H)+R.choice(["","\n"]) for _ in range(R.randint(1,8))).encode()
for i,d in enumerate(docs()):
    for j,r in enumerate(regs):
        try: v=repr([tuple(getattr(x,s) for s in x.__slots__) if hasattr(x,'__slots__') else tuple(vars(x).values()) if hasattr(x,'__dict__') else tuple(x) for x in identity.node_facts(G(),d,'ADR-1',r)])
        except Exception as e: v=type(e).__name__+str(e)[:200]
        print(i,j,hashlib.sha1(v.encode()).hexdigest()[:12],v[:300] if i>=45 else '',repr(d)[:200] if i>=45 else '')
