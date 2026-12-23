"""Repair 6: a bump with a horizon change; before landing, and what lands. 'forward','first','remove','back'"""
from sh import *
case,remote=sys.argv[1],bool(int(sys.argv[2]))
r=R('hz-%s-%d'%(case,remote),reg('spec','SPEC','docs/spec')+num('spec'),{'README.md':'# x\n'},remote=remote)
H=lambda:r('git rev-parse HEAD',q=1).strip()
r('tessr mint spec One',q=1); r.w('docs/spec/SPEC-1.md','# SPEC-1 — One\n\n## 1. Errors\n\nEvery failed call is retried twice by the client.\n'); r.save('one'); z=H(); r.w('README.md','# x\n\nAs SPEC-1.1 says.\n'); r.save('cite'); a=H()
if case!='first': r(f'tessr setup horizon {a}',q=1); r.save('h'); r('tessr sync',q=2)
r.w('docs/spec/SPEC-1.md','# SPEC-1 — One\n\n## 1. Colours\n\nThe palette holds blue, green and an unusual orange.\n'); r.save('rewrite',nv=1); x=H(); r('tessr check --tree default')
r.b='new'; r.bump(); t=r.r(C)
if case in('first',): r.w(C,t+f'\n[horizon]\nstart = "{x}"\n')
if case=='forward': r.w(C,t.replace(a,x))
if case=='remove': r.w(C,t.replace(f'[horizon]\nstart = "{a}"\n',''))
if case=='back': r.w(C,t.replace(a,z))
if case=='bogus': r.w(C,t.replace(a,'1'*40))
r('tessr check'); r('tessr check --tree worktree'); r('git add -A; tessr check --tree staged'); r('tessr check --tree staged --changed'); r('tessr check --tree staged --fetched 2>&1 | tail -3'); r('git commit -qm bump'); r('tessr fix --plan');  r('tessr brief SPEC-1.1'); r('tessr status')
r('git switch -qc w; git commit -qnm both'); r('tessr check --tree HEAD'); r('tessr check --tree HEAD --changed'); 
if case in('first','forward'):
    r('git reset -q --soft main'); r.w(C,t if case=='forward' else t); r('git add -A; git commit -qm bump'); r('git switch -q main; git merge -q w'+('; git push -q origin main' if remote else '')); r('tessr check --tree default')
    r.w(C,t+f'\n[horizon]\nstart = "{x}"\n' if case=='first' else t.replace(a,x)); r('git add -A; git commit -m move')
else: r('tessr fix'); r('git diff HEAD --stat; git diff main -- .tessera'); r('git add -A; git commit -qm repaired'); r('tessr check --tree HEAD')
r.stop()
