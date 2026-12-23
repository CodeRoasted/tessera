"""Which edit is hidden by a build that reads another folder in history (wrong-folder)."""
from sh import *
from p2 import base
BINS['new']=sys.argv[1]
E={'rewrite':lambda r:r.e('docs/spec/SPEC-1.md','## 1. Errors\n\nThe errors it raises.','## 1. Faults\n\nQuite other words here.'),
'retitle':lambda r:r.e('docs/spec/SPEC-1.md','## 1. Errors','## 1. Errors renamed'),
'remove':lambda r:r.e('docs/spec/SPEC-1.md','## 1. Errors\n\nThe errors it raises.\n',''),
'exchange':lambda r:r.w('docs/spec/SPEC-1.md','# SPEC-1 — One\n\n## 1. Limits\n\nThe limits it keeps.\n\n## 2. Errors\n\nThe errors it raises.\n'),
'free number':lambda r:r.e('docs/spec/SPEC-1.md','## 1. Errors','## 9. Errors')}
for n,f in E.items():
    r=base('x20'); f(r); r.save('e',nv=1); r('tessr check',q=2); a=re.findall(r'\[(E-\S+)\]: (\S+):',r.o); r.b='new'; r.bump(); r('tessr check',q=2); b=re.findall(r'\[(E-\S+)\]: (\S+):',r.o); print(n,'dev6',a,'build',b,'SAME' if a==b else 'DIFFERS'); r.stop()
