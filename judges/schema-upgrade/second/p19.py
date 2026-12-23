"""Which seeds read a storage path in history: a folder move under dev6, then a rewrite, judged by a build."""
from sh import *
from p2 import base
import sys
if len(sys.argv)>1: BINS['new']=sys.argv[1]
r=base('x19'); r.e('docs/spec/SPEC-1.md','## 1. Errors\n\nThe errors it raises.','## 1. Faults\n\nQuite other words here.'); r.save('rewrite',nv=1); r('tessr check --tree default')
r.b='new'; r.bump(); r('tessr check'); r.stop()
