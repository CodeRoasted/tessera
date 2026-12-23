"""C1: python3 repair_refused.py [bin folder of the build, default the wheel of d2a1c153]. Exit 1 while the defect stands.
A dev6 repository excludes fix/**; the commit that lands the bump also breaks the configuration; the repair of it is refused
on a file its configuration excludes. Two controls run beside: dev6 alone, and a clean bump landed first."""
from sh import *
if len(sys.argv)>1: BINS['new']=str(Path(sys.argv[1]).resolve())
def go(case,cite):
    r=R('repro1',reg('spec','SPEC','docs/spec')+num('spec')+'\n[citations]\nexclude = ["fix/**"]\n',{'README.md':'# x\n'})
    r('tessr mint spec One',q=1); r.w('docs/spec/SPEC-1.md','# SPEC-1 — One\n\n## 1. Errors\n\nText.\n'); r.w('fix/a.md',f'As {cite} says.\n'); r.save('docs')
    r('tessr check --tree default',q=1)
    if case!='dev6 alone': r.b='new'; r.bump()
    good=r.r(C)
    if case=='clean bump first': r.save('the bump')
    r.w(C,good.replace('counter_start = 1','counter_start = 1\nbogus = 2')); r.save('a defect lands',nv=1)
    r.w(C,good); o=r('git add -A; tessr check --tree staged; git commit -q -m "The repair"'); rc=r.rc; r.stop(); return rc
res={(c,s):go(c,s) for c in ('dev6 alone','clean bump first','defect in the bump') for s in ('SPEC-1.9','SPEC-99')}
for k,v in res.items(): print('repair','passes ' if v==0 else 'REFUSED',*k)
sys.exit(any(v for k,v in res.items()))
