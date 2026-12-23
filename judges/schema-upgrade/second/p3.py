from sh import *
def mk(name,remote=True):
    r=R(name,reg('spec','SPEC','docs/spec')+num('spec')+'\n[citations]\ndebt = ["journal.md"]\n',{'README.md':'# x\n','journal.md':'# J\n\nJanuary: SPEC-150.\n'},remote)
    r('tessr mint spec One',q=1); r.save('one'); return r
for where in ('old beside nothing','new in bump','new after bump','new branch commit HEAD','pre-bump, no-verify'):
    r=mk('p3'); print('########',where)
    grow=lambda: r.w('journal.md',r.r('journal.md')+'\nFebruary: SPEC-151 and SPEC-152.\n')
    if where.startswith('old'): grow(); r('tessr check'); r('git add -A; git commit -m x'); 
    elif where=='new in bump': r.b='new'; r.bump(); grow(); r('tessr check');r('git add -A; git commit -m x'); r('tessr check --tree HEAD'); r('git push -q origin main; tessr check --tree default')
    elif where=='new after bump': r.b='new'; r.bump(); r('git add -A; git commit -qm bump'); grow(); r('tessr check'); r('git add -A; git commit -m x')
    elif where.startswith('new branch'): r.b='new'; r('git switch -q -c t'); r.bump(); grow(); r('git add -A; git commit --no-verify -qm bump'); r('tessr check --tree HEAD')
    else: grow(); r.save('grown',nv=1); r.b='new'; r.bump(); r('tessr check'); r('git add -A; git commit -m bump')
    r.stop()
