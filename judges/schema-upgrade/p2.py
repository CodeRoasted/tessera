from sh import *
import sys
def base(name,remote=True,extra=''):
    r=R(name,reg('spec','SPEC','docs/spec')+num('spec')+extra,{'README.md':'# x\n'},remote)
    r("tessr mint spec One && tessr mint spec Two",q=1)
    r.w('docs/spec/SPEC-1.md','# SPEC-1 — One\n\n## 1. Errors\n\nThe errors it raises.\n\n## 2. Limits\n\nThe limits it keeps.\n')
    r.w('README.md','# x\n\nSee SPEC-1.1 and SPEC-1.2.\n'); r.save('docs'); return r
def H(t): print('\n######## '+t)
def a():
    H('red Default branch at upgrade: stale citation (dev6 next: tessr fix), --no-verify landed')
    r=base('a'); r.e('docs/spec/SPEC-1.md','## 1. Errors','## 4. Errors'); r.save('renumbered by hand',nv=1)
    r('tessr check'); r.b='new'; r('tessr check'); r.bump(); r('tessr check'); r('tessr fix'); r('tessr check'); r('git add -A; git commit -m bump'); r.stop()
def b():
    H('red Default branch: unregistered file landed under dev6')
    r=base('b'); r.w('docs/spec/new.md','# New\n'); r.save('loose',nv=1)
    r('tessr check'); r.b='new'; r.bump(); r('tessr check'); r('tessr adopt docs/spec/new.md --plan');r('tessr adopt docs/spec/new.md'); r('git add -A; git commit -m bump'); r.stop()
def c():
    H('bump with an id a dev6 colleague minted: ledger entry not on tree; local mode; sections')
    r=base('c',remote=False); r.b='new'; r.bump(); r('tessr check'); r('tessr check --changed'); r('git add -A; git commit -m bump'); r('tessr check --tree default'); r('tessr status'); r('tessr mint spec Three'); r.stop()
def d():
    H('identity baseline beside the bump: each standing, run as printed')
    for remote in (True,False):
        r=base('d%d'%remote,remote); r.b='new'; r.bump(); tip=r('git rev-parse HEAD',q=1).strip()
        r.w(C,r.r(C)+f'\n[identity]\nbaseline = "{tip}"\n'); r('tessr check --tree staged',q=2); r('git add -A; git commit -m both')
        r('git switch -q -c topic; git add -A; git commit -m both'); r('git switch -q main'); 
        r.w(C,r.r(C).split('\n[identity]')[0]+'\n'); r('git add -A; git commit -qm bump'); tip2=r('git rev-parse HEAD',q=1).strip()
        r.w(C,r.r(C).rstrip('\n')+f'\n\n[identity]\nbaseline = "{tip2}"\n'); r('git add -A; git commit -m baseline')
        if remote: r('git push origin main; git commit -m baseline && git push origin main')
        r('tessr check --tree default'); r.stop()
def e():
    H('merge main (moved by dev6) into the bump branch, and a dev6 colleague config change')
    r=base('e'); r('git switch -q -c bump'); r.b='new'; r.bump(); r('git add -A; git commit -qm bump'); r.b='old'
    r('git switch -q main'); r.e(C,'[allocator]\nremote = "origin"','[allocator]\nremote = "origin"\n\n[policy]\nadopt_on_commit = true'); r.e('docs/spec/SPEC-1.md','limits it keeps','limits it keeps now'); r.save('main moves')
    r.b='new'; r('git switch -q bump && git merge -m m origin/main'); r('tessr check --tree HEAD'); r('git push -q origin HEAD:main; git switch -q main; git pull -q; tessr check --tree default'); r.stop()
def f():
    H('config whose schema line is followed: defects under 14 accepted, shapes caps raise during bump')
    r=base('f',extra='\n[registries.spec.shape]\nenforce = "new"\nmax_lines = 5\n'); 
    r('tessr check --tree default'); r.e('docs/spec/SPEC-1.md','The errors it raises.','The errors it raises.\n\nMore.\n\nMore again.'); r.save('grow'); r('tessr check --tree default')
    r.b='new'; r.bump(); r('git add -A; tessr check --tree staged'); r.e(C,'max_lines = 5','max_lines = 40'); r('git add -A; tessr check --tree staged'); r.stop()
if __name__=="__main__":
    for x in sys.argv[1:]: globals()[x]()
