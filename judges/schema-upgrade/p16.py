from sh import *
from p2 import base,H
H('unreleased schema 13 -> 15')
r=base('x13'); r.bump(13); r.save('13',nv=1); r.b='new'; r('tessr check --tree default'); r.bump(15); r('git add -A; git commit -m b'); n=re.findall(r'set (baseline = "\w+") under',r.o)
if n:
    r('git stash -q'); r.w(C,r.r(C)+f'\n[identity]\n{n[0]}\n'); r('git add -A; git commit --no-verify -qm baseline; git push -q origin main'); r.bump(15); r('git add -A; git commit -m b; git push -q origin main; tessr check --tree default')
r.stop()
H('three-dot: 14 history with an unreadable (defective) commit in it, --changed, blame'); 
r=base('y'); r.e(C,'counter_start = 1','counter_start = 1\nbogus = 1'); r.e('docs/spec/SPEC-1.md','## 1. Errors\n\nThe errors it raises.','## 1. Faults\n\nQuite other words here.'); r.save('defect+rewrite',nv=1); r.e(C,'\nbogus = 1',''); r.save('repair',nv=1); r('tessr check --tree default'); r.b='new'; r.bump(); r('tessr check'); r.stop()
H('conflict markers in config: bump vs policy change'); 
r=base('z'); r('git switch -q -c bump'); r.b='new'; r.bump(); r('git commit -qam bump'); r('git switch -q main'); r.b='old'; r.w(C,r.r(C).replace('schema = 14\n','schema = 14\n# the team rule\n')); r.save('c'); r.b='new'; r('git merge bump'); r('tessr check'); r.stop()
