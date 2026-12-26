import sys,time,re
from tessr.documents.forms import node_table
from tessr.documents.markdown import parse
from tessr.citations import identity
from types import SimpleNamespace
import subprocess
from tessr.config.config import *
text=open('docs/adr/ADR-033-scopes-one-knowledge-base-across-repositories-each-repository-judging-its-own-citations.md','rb').read()
def t(f,n=3):
    b=1e9
    for _ in range(n):
        s=time.perf_counter(); f(); b=min(b,time.perf_counter()-s)
    return b*1000
print(len(text),'bytes parse %.1f ms'%t(lambda:parse(text)))
import tessr.documents.forms as F
import inspect
for name,mk in dict(plain=lambda n:b'# A\n\n'+b'word word\n'*(n//10), heads=lambda n:b'# A\n\n'+b'## 2. x\n\n'*(n//9), brack=lambda n:b'# A\n\n## 2. '+b'['*n, brack2=lambda n:b'# A\n\n## 2. '+b'[a]('*(n//4), quote=lambda n:b'# A\n\n'+b'>'*n+b'\n', star=lambda n:b'# A\n\n## 2. '+b'*a **'*(n//5), tick=lambda n:b'# A\n\n## 2. '+b''.join(b'`'*i+b' ' for i in range(int((2*n)**.5))), lt=lambda n:b'# A\n\n## 2. '+b'<a '*(n//3), lists=lambda n:b'# A\n\n'+b''.join(b' '*i+b'- a\n' for i in range(int((2*n)**.5)))).items():
    for n in (20000,40000,80000):
        d=mk(n)
        for fn in ('table',):
            try: r='%.0f ms'%t(lambda:node_table(d,'ADR-1',None),1)
            except BaseException as e: r=type(e).__name__
            print(name,n,r,end='; ',flush=True)
    print()
