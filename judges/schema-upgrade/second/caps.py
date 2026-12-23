from sh import *
SH='''
[registries.specs.shape]
enforce = "new"
max_lines = 12

[[registries.specs.shape.sections]]
title = "S1"
max_lines = 6
'''
def body(n,secs,t='SPEC-1 — Old'): return f'# {t}\n'+''.join(f'\n## {s}. S{s}\n\n'+''.join(f'Line number {i}.\n' for i in range(n)) for s in range(1,secs+1))
def caps(o): return [(l.split('error[')[1].split(']')[0],o[i+1].strip()) for o in [o.splitlines()] for i,l in enumerate(o) if 'error[' in l and 'SHAPE' in l]
def setup(name,remote=True):
    r=R(name,reg('specs','SPEC','docs/specs')+num('specs'),{'README.md':'# x\n'},remote=remote); r("tessr mint specs Old",q=1); r.w('docs/specs/SPEC-1.md',body(10,2)); r.save('d')
    r.w(C,r.r(C)+SH); r.save('shape'); r.w('docs/specs/SPEC-1.md',body(12,3)); r.save('grow'); r('tessr mint specs New',q=1); 
    p=[l for l in r('git status --porcelain -uall',q=1).split() if 'SPEC-2' in l][0]; t=r.r(p).splitlines()[0][2:]; r.w(p,body(9,2,t)); r.save('new',nv=1); r.p2=p; return r
def show(tag,o): print('##',tag); [print('   ',*c) for c in caps(o)]; 
if __name__=='__main__':
  for remote in (True,False):
    r=setup('caps%d'%remote,remote); show('dev6 default',r('tessr check --tree default',q=2))
    r.b='new'; r.bump(); show('worktree',r('tessr check',q=2)); r('git add -A',q=1); show('staged',r('tessr check --tree staged',q=2)); show('changed',r('tessr check --changed',q=2)); show('hook on main',r('git commit -m bump',q=2)); print('rc',r.rc, r.o[-300:])
    r('git switch -qc b',q=1); r('git commit -qnam bump --no-verify',q=2); show('HEAD on branch',r('tessr check --tree HEAD',q=2)); show('HEAD --changed on branch',r('tessr check --tree HEAD --changed',q=2)); show('json',''); 
    js=r('tessr check --tree HEAD --json',q=2); print('   json raise:', 'or raise' in js, len(re.findall('shorten',js)))
    r(f'tessr explain E-SHAPE-LINES | head -5',q=2)
    # follow
    r.w('docs/specs/SPEC-1.md',body(10,2)); r.w(r.p2,body(1,1,r.r(r.p2).splitlines()[0][2:])); r('git add -A; git commit -m short'); r('tessr check --tree HEAD')
    r('git switch -q main; git merge -q --no-ff -m merge b',q=1); r('tessr check --tree HEAD'); 
    if remote: r('git push -q origin main')
    r('tessr check --tree default'); r.w('docs/specs/SPEC-1.md',body(12,3)); show('after landing worktree',r('tessr check',q=2)); show('after landing changed',r('tessr check --changed',q=2)); r('git add -A',q=1); show('hook',r('git commit -m x',q=2)); r.stop()
